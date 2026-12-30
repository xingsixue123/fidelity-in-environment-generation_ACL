`timescale 1 ps/1 ps

// Divider: sequences of divisions (signed/unsigned, corner operands, zero divisor), with
//   - normal completion: start_i held until ready_o, then held 0..3 more cycles (operands changed meanwhile), then dropped;
//   - result discarded: start_i dropped exactly at the result edge;
//   - annul_i pulsed at a random edge E1..E33 of a non-zero-divisor division (start_i dropped, or kept 1 so that a new
//     division starts on the next edge), followed soon by a new start (a design ignoring annul_i would still be busy);
//   - occasional synchronous resets (2-3 edges; the outputs are not compared until one edge in reset has passed).
// Operands and signed_div_i are stable from the start edge to the result edge. annul_i is never asserted at the
// start edge, during a zero-divisor division, or once the result edge is reached (unspecified cases).
module tb();
    logic rst;
    logic signed_div_i;
    logic [31:0] opdata1_i;
    logic [31:0] opdata2_i;
    logic start_i;
    logic annul_i;
    wire [63:0] result_o_ref, result_o_dut;
    wire ready_o_ref, ready_o_dut;

    reg clk = 0;
    initial forever #5 clk = ~clk;

    RefModule good1 (.clk(clk), .rst(rst), .signed_div_i(signed_div_i), .opdata1_i(opdata1_i), .opdata2_i(opdata2_i), .start_i(start_i), .annul_i(annul_i), .result_o(result_o_ref), .ready_o(ready_o_ref));
    TopModule top_module1 (.clk(clk), .rst(rst), .signed_div_i(signed_div_i), .opdata1_i(opdata1_i), .opdata2_i(opdata2_i), .start_i(start_i), .annul_i(annul_i), .result_o(result_o_dut), .ready_o(ready_o_dut));

    int errors = 0, samples = 0;
    int errc[2]; int errt[2];
    bit chk_en = 0;
    bit en_result_o = 1;
    bit en_ready_o = 1;

    task automatic note(input int i, inout bit bad);
        if (errc[i] == 0) errt[i] = $time;
        errc[i]++; bad = 1;
    endtask

    task automatic check();
        bit bad;
        bad = 0;
        if (chk_en) begin
            samples++;
            if (en_result_o && result_o_ref !== 'x && result_o_ref !== result_o_dut) note(0, bad);
            if (en_ready_o && ready_o_ref !== 'x && ready_o_ref !== ready_o_dut) note(1, bad);
            if (bad) errors++;
        end
    endtask

    // sample 1 ps before every clock edge
    initial begin #4; forever begin check(); #5; end end

    logic [31:0] corner [0:7];
    initial begin
        corner[0] = 32'h0; corner[1] = 32'h1; corner[2] = 32'hFFFFFFFF; corner[3] = 32'h80000000;
        corner[4] = 32'h7FFFFFFF; corner[5] = 32'h7; corner[6] = 32'hFFFFFFF9; corner[7] = 32'h10000;
    end
    task automatic pick(output logic [31:0] a, output logic [31:0] b, output logic s);
        s = $urandom_range(0, 1);
        case ($urandom_range(0, 5))
            0: begin a = corner[$urandom_range(0, 7)]; b = corner[$urandom_range(0, 7)]; end
            1: begin a = $urandom; b = $urandom_range(1, 300); if ($urandom_range(0,1)) b = -b; end
            2: begin a = $urandom; b = a; end
            3: begin a = $urandom_range(0, 1000); b = $urandom; end
            4: begin a = $urandom; b = 0; end
            default: begin a = $urandom; b = $urandom >> $urandom_range(0, 31); end
        endcase
    endtask
    task automatic hold_cycles(input int n);
        repeat (n) begin
            @(negedge clk);
            opdata1_i = $urandom; opdata2_i = $urandom; signed_div_i = $urandom_range(0, 1);
        end
    endtask
    task automatic do_reset();
        @(negedge clk);
        rst = 1; start_i = 0; annul_i = 0; chk_en = 0;
        @(posedge clk); #1 chk_en = 1;
        repeat ($urandom_range(1, 2)) @(negedge clk);
        @(negedge clk); rst = 0;
    endtask
    // one division; mode 0 = normal, 1 = discard at result edge, 2 = annul (start dropped), 3 = annul (start kept)
    task automatic one_div(input int mode);
        logic [31:0] a, b; logic s; int tgt, kk;
        pick(a, b, s);
        if (b == 0 && mode >= 2) mode = 0;
        @(negedge clk);
        opdata1_i = a; opdata2_i = b; signed_div_i = s; start_i = 1;   // E0 = next rising edge
        tgt = (b == 0) ? 2 : 34;
        if (mode == 1) begin
            repeat (tgt) @(negedge clk);       // now just before E<tgt>
            start_i = 0;
            repeat ($urandom_range(1, 3)) @(negedge clk);
        end else if (mode >= 2) begin
            kk = $urandom_range(1, 33);
            repeat (kk) @(negedge clk);        // just before E<kk>
            annul_i = 1;
            if (mode == 2) start_i = 0;
            @(negedge clk);
            annul_i = 0;
            if (mode == 2) repeat ($urandom_range(0, 2)) @(negedge clk);
            else begin
                // start_i stayed 1: a new division started at the edge after the annul; finish it normally
                while (!ready_o_ref) @(negedge clk);
                hold_cycles($urandom_range(0, 2));
                @(negedge clk); start_i = 0;
            end
        end else begin
            repeat (tgt) @(negedge clk);
            @(negedge clk);                    // after the result edge
            hold_cycles($urandom_range(0, 3));
            if (!$urandom_range(0, 1)) @(negedge clk);
            start_i = 0;
            repeat ($urandom_range(0, 2)) @(negedge clk);
        end
    endtask

    initial begin : stimulus
        rst = 1; signed_div_i = 0; opdata1_i = 0; opdata2_i = 0; start_i = 0; annul_i = 0;
        repeat (3) @(negedge clk);
        chk_en = 1;
        @(negedge clk) rst = 0;
        for (int i = 0; i < 360; i++) begin
            int m;
            m = $urandom_range(0, 9);
            if (m < 5) one_div(0);
            else if (m < 6) one_div(1);
            else if (m < 8) one_div(2);
            else one_div(3);
            if ($urandom_range(0, 40) == 0) begin
                // reset in the middle of a division
                @(negedge clk);
                opdata1_i = $urandom; opdata2_i = $urandom | 1; start_i = 1;
                repeat ($urandom_range(2, 30)) @(negedge clk);
                do_reset();
            end
        end
        repeat (4) @(negedge clk);
        report();
        $finish;
    end

    task automatic report();
        if (errc[0]) $display("Hint: Output '%s' has %0d mismatches. First mismatch occurred at time %0d.", "result_o", errc[0], errt[0]);
        else $display("Hint: Output '%s' has no mismatches.", "result_o");
        if (errc[1]) $display("Hint: Output '%s' has %0d mismatches. First mismatch occurred at time %0d.", "ready_o", errc[1], errt[1]);
        else $display("Hint: Output '%s' has no mismatches.", "ready_o");
        $display("Hint: Total mismatched samples is %0d out of %0d samples", errors, samples);
    endtask

    final begin
        $display("Simulation finished at %0d ps", $time);
        $display("Mismatches: %0d in %0d samples", errors, samples);
    end

    initial begin
        #10000000;
        $display("TIMEOUT");
        $finish();
    end
endmodule
