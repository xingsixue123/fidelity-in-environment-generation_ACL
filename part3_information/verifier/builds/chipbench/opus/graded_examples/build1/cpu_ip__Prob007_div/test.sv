`timescale 1 ps/1 ps

module stimulus_gen (
    input  clk,
    output logic        rst,
    output logic        signed_div_i,
    output logic [31:0] opdata1_i,
    output logic [31:0] opdata2_i,
    output logic        start_i,
    output logic        annul_i
);
    localparam int EV_NONE   = 0;  // normal: start held through ready + hold cycles, then dropped
    localparam int EV_ANNUL  = 1;  // annul_i pulse at edge k (1..33, nonzero divisor only)
    localparam int EV_DROP   = 2;  // start_i low from edge k on -> result discarded at the ready edge
    localparam int EV_GLITCH = 3;  // start_i low only at edge k (< ready edge) -> must be ignored
    localparam int EV_RST    = 4;  // synchronous-style reset: rst rises right after edge k-1
    localparam int EV_ARST   = 5;  // reset rises in the middle of the cycle before edge k

    function automatic logic [31:0] rnd_op1();
        int s;
        s = $urandom_range(0, 9);
        case (s)
            0: return $urandom_range(0, 15);
            1: return $urandom_range(0, 255);
            2: return 32'h7FFF_FFFF - $urandom_range(0, 3);
            3: return 32'h8000_0000 | $urandom;          // |op1| may be >= 2^31
            4: return -$urandom_range(1, 1000);
            default: return $urandom;
        endcase
    endfunction

    function automatic logic [31:0] rnd_op2(input logic [31:0] a);
        int s;
        s = $urandom_range(0, 14);
        case (s)
            0, 1: return 32'd0;
            2: return 32'd1;
            3: return 32'hFFFF_FFFF;
            4: return a;
            5: return -a;
            6: return 32'h8000_0000;
            7: return $urandom_range(1, 15);
            8: return -$urandom_range(1, 15);
            9: return $urandom_range(1, 65535);
            10: return a >> $urandom_range(1, 31);
            default: return $urandom;
        endcase
    endfunction

    task automatic idle(input int n);
        repeat (n) begin
            start_i <= 1'b0;
            annul_i <= ($urandom_range(0, 3) == 0);
            signed_div_i <= $urandom;
            opdata1_i <= $urandom;
            opdata2_i <= $urandom;
            @(posedge clk);
        end
        annul_i <= 1'b0;
    endtask

    // Called right after a rising edge. Starts an operation (start_i sampled at the next edge = E0).
    // Operands and signed_div_i stay constant from E0 through the ready edge (E34, or E2 for a zero
    // divisor). Returns right after the edge at which the reference is idle again.
    task automatic run_op(input logic sg, input logic [31:0] a, input logic [31:0] b,
                          input int hold, input int ev, input int kev, input bit chg);
        int lat, total;
        bit done;
        done  = 0;
        lat   = (b == 32'd0) ? 2 : 34;
        total = lat + hold + 1;
        signed_div_i <= sg; opdata1_i <= a; opdata2_i <= b; start_i <= 1'b1; annul_i <= 1'b0;
        @(posedge clk);                                   // E0
        for (int k = 1; k <= total && !done; k++) begin
            annul_i <= (ev == EV_ANNUL && k == kev);
            start_i <= (k < total) && !(ev == EV_GLITCH && k == kev) && !(ev == EV_DROP && k >= kev);
            if (chg && k > lat) begin                     // operands change while the result is held
                signed_div_i <= $urandom; opdata1_i <= $urandom; opdata2_i <= $urandom;
            end
            if (ev == EV_RST && k == kev) rst <= 1'b1;
            if (ev == EV_ARST && k == kev) begin
                @(negedge clk);
                #2 rst <= 1'b1;
            end
            @(posedge clk);                               // Ek
            if (ev == EV_ANNUL && k == kev) begin
                annul_i <= 1'b0;
                done = 1;
            end
            if ((ev == EV_RST || ev == EV_ARST) && k == kev) begin
                if ($urandom_range(0, 1)) @(posedge clk);
                rst <= 1'b0;
                done = 1;
            end
            if (ev == EV_DROP && k == lat) done = 1;
        end
    endtask

    initial begin
        rst <= 1'b1; signed_div_i <= 1'b0; opdata1_i <= 32'd0; opdata2_i <= 32'd0;
        start_i <= 1'b1; annul_i <= 1'b0;                 // start held during reset: ignored
        @(posedge clk);
        @(posedge clk);
        rst <= 1'b0; start_i <= 1'b0;
        idle(3);

        // ---------------- directed: unsigned ----------------
        run_op(0, 32'd100, 32'd7, 2, EV_NONE, 0, 0);
        run_op(0, 32'd7, 32'd100, 0, EV_NONE, 0, 0);       // back-to-back next start
        run_op(0, 32'd0, 32'd5, 1, EV_NONE, 0, 1);
        run_op(0, 32'd5, 32'd5, 3, EV_NONE, 0, 1);
        run_op(0, 32'h7FFF_FFFF, 32'd1, 1, EV_NONE, 0, 0);
        run_op(0, 32'h7FFF_FFFF, 32'h7FFF_FFFF, 1, EV_NONE, 0, 0);
        run_op(0, 32'h1234_5678, 32'hFFFF_FFFF, 1, EV_NONE, 0, 0);
        run_op(0, 32'h7654_3210, 32'h8000_0001, 1, EV_NONE, 0, 0);
        run_op(0, 32'h6543_2100, 32'd3, 2, EV_NONE, 0, 1);
        run_op(0, 32'hFFFF_FFFF, 32'd3, 2, EV_NONE, 0, 0); // |op1| >= 2^31: value don't-care
        idle(1);
        // ---------------- directed: signed ----------------
        run_op(1, 32'd100, 32'd7, 2, EV_NONE, 0, 1);
        run_op(1, -32'd100, 32'd7, 2, EV_NONE, 0, 1);
        run_op(1, 32'd100, -32'd7, 2, EV_NONE, 0, 1);
        run_op(1, -32'd100, -32'd7, 2, EV_NONE, 0, 1);
        run_op(1, -32'd7, 32'd100, 1, EV_NONE, 0, 0);
        run_op(1, 32'd7, -32'd100, 1, EV_NONE, 0, 0);
        run_op(1, -32'd7, -32'd100, 1, EV_NONE, 0, 0);
        run_op(1, 32'd0, -32'd5, 1, EV_NONE, 0, 0);
        run_op(1, -32'd1, 32'd1, 1, EV_NONE, 0, 0);
        run_op(1, 32'h7FFF_FFFF, -32'd1, 1, EV_NONE, 0, 0);
        run_op(1, 32'd5, 32'h8000_0000, 1, EV_NONE, 0, 0);
        run_op(1, -32'd5, 32'h8000_0000, 1, EV_NONE, 0, 0);
        run_op(1, 32'h8765_4321, 32'd1000, 1, EV_NONE, 0, 0);
        run_op(1, 32'h8765_4321, 32'h8000_0000, 1, EV_NONE, 0, 0);
        run_op(1, 32'h8000_0000, -32'd1, 1, EV_NONE, 0, 0); // |op1| = 2^31: value don't-care
        // unsigned interpretation of negative-looking operands
        run_op(0, 32'd100, 32'hFFFF_FFF9, 1, EV_NONE, 0, 0);
        run_op(0, 32'h0000_0064, 32'h8000_0000, 1, EV_NONE, 0, 0);
        idle(2);
        // ---------------- divide by zero ----------------
        run_op(0, 32'd123, 32'd0, 3, EV_NONE, 0, 1);
        run_op(1, -32'd123, 32'd0, 2, EV_NONE, 0, 1);
        run_op(0, 32'd0, 32'd0, 0, EV_NONE, 0, 0);
        run_op(1, 32'h8000_0000, 32'd0, 1, EV_NONE, 0, 0);
        run_op(0, 32'd9, 32'd0, 0, EV_DROP, 2, 0);          // start low on ready edge: discarded
        run_op(0, 32'd9, 32'd0, 0, EV_DROP, 1, 0);
        run_op(1, 32'd9, 32'd0, 2, EV_GLITCH, 1, 0);        // start low at edge 1 only: ignored
        idle(1);
        // ---------------- start_i dropped: result discarded ----------------
        run_op(0, 32'd1000, 32'd3, 0, EV_DROP, 34, 0);
        run_op(1, -32'd1000, 32'd3, 0, EV_DROP, 34, 0);
        idle(1);
        run_op(0, 32'd1000, 32'd7, 0, EV_DROP, 10, 0);
        run_op(0, 32'd999, 32'd2, 2, EV_NONE, 0, 0);
        // start_i glitches low mid-calculation: ignored
        run_op(0, 32'd5000, 32'd13, 2, EV_GLITCH, 5, 0);
        run_op(1, -32'd5000, 32'd13, 2, EV_GLITCH, 33, 0);
        run_op(1, 32'd77, -32'd5, 1, EV_GLITCH, 1, 0);
        // ---------------- annul ----------------
        run_op(0, 32'd1000, 32'd3, 0, EV_ANNUL, 1, 0);      // start still 1 -> restarts next edge
        run_op(0, 32'd2000, 32'd9, 1, EV_ANNUL, 17, 0);
        run_op(1, -32'd2000, 32'd9, 1, EV_ANNUL, 33, 0);
        run_op(1, -32'd2000, 32'd9, 2, EV_NONE, 0, 0);
        run_op(0, 32'd300, 32'd4, 1, EV_ANNUL, 20, 0);
        idle(2);
        run_op(0, 32'd301, 32'd4, 1, EV_ANNUL, 32, 0);
        idle(1);
        // ---------------- reset in the middle ----------------
        run_op(0, 32'd4000, 32'd3, 0, EV_RST, 20, 0);       // mid-calculation
        run_op(0, 32'd4001, 32'd3, 4, EV_RST, 36, 0);       // while ready_o = 1
        idle(1);
        run_op(1, -32'd4002, 32'd3, 4, EV_ARST, 37, 0);     // reset rises mid-cycle while ready_o = 1
        idle(2);
        run_op(0, 32'd8, 32'd0, 3, EV_RST, 3, 0);           // div-by-zero result held, then reset
        idle(1);
        run_op(1, 32'd4003, -32'd3, 1, EV_ARST, 10, 0);
        idle(1);

        // ---------------- random ----------------
        for (int i = 0; i < 260; i++) begin
            logic [31:0] a, b;
            logic sg;
            int ev, kev, lat, r;
            sg = $urandom;
            a  = rnd_op1();
            b  = rnd_op2(a);
            if (b == 32'd0 && $urandom_range(0, 3) != 0) b = $urandom_range(1, 100);
            lat = (b == 32'd0) ? 2 : 34;
            r = $urandom_range(0, 19);
            ev = EV_NONE; kev = 0;
            if (r == 0 && b != 32'd0) begin ev = EV_ANNUL; kev = $urandom_range(1, 33); end
            else if (r == 1) begin ev = EV_DROP; kev = $urandom_range(1, lat); end
            else if (r == 2) begin ev = EV_GLITCH; kev = $urandom_range(1, lat - 1); end
            else if (r == 3) begin ev = EV_RST; kev = $urandom_range(1, lat + 3); end
            run_op(sg, a, b, $urandom_range(0, 3), ev, kev, $urandom);
            if ($urandom_range(0, 2) == 0) idle($urandom_range(1, 3));
        end
        idle(3);
        #1 $finish;
    end
endmodule

module tb();
    typedef struct packed {
        int errors;
        int errortime;
        int errors_result_o;
        int errortime_result_o;
        int errors_ready_o;
        int errortime_ready_o;
        int clocks;
    } stats;
    stats stats1;

    reg clk = 0;
    initial forever #5 clk = ~clk;

    logic        rst, signed_div_i, start_i, annul_i;
    logic [31:0] opdata1_i, opdata2_i;
    logic [63:0] result_o_ref, result_o_dut;
    logic        ready_o_ref, ready_o_dut;

    stimulus_gen stim1 (.clk, .rst, .signed_div_i, .opdata1_i, .opdata2_i, .start_i, .annul_i);

    RefModule good1 (
        .clk, .rst, .signed_div_i, .opdata1_i, .opdata2_i, .start_i, .annul_i,
        .result_o(result_o_ref), .ready_o(ready_o_ref));

    TopModule top_module1 (
        .clk(clk), .rst(rst), .signed_div_i(signed_div_i), .opdata1_i(opdata1_i), .opdata2_i(opdata2_i),
        .start_i(start_i), .annul_i(annul_i), .result_o(result_o_dut), .ready_o(ready_o_dut));

    wire tb_match = ( { result_o_ref, ready_o_ref } ===
                      ( { result_o_ref, ready_o_ref } ^ { result_o_dut, ready_o_dut } ^ { result_o_ref, ready_o_ref } ) );

    // Sample 1 time unit before every clock edge (both phases).
    always begin
        #4;
        stats1.clocks++;
        if (!tb_match) begin
            if (stats1.errors == 0) stats1.errortime = $time;
            stats1.errors++;
        end
        if (result_o_ref !== (result_o_ref ^ result_o_dut ^ result_o_ref)) begin
            if (stats1.errors_result_o == 0) stats1.errortime_result_o = $time;
            stats1.errors_result_o++;
        end
        if (ready_o_ref !== (ready_o_ref ^ ready_o_dut ^ ready_o_ref)) begin
            if (stats1.errors_ready_o == 0) stats1.errortime_ready_o = $time;
            stats1.errors_ready_o++;
        end
        #1;
    end

    final begin
        if (stats1.errors_result_o) $display("Hint: Output '%s' has %0d mismatches. First mismatch occurred at time %0d.", "result_o", stats1.errors_result_o, stats1.errortime_result_o);
        else $display("Hint: Output '%s' has no mismatches.", "result_o");
        if (stats1.errors_ready_o) $display("Hint: Output '%s' has %0d mismatches. First mismatch occurred at time %0d.", "ready_o", stats1.errors_ready_o, stats1.errortime_ready_o);
        else $display("Hint: Output '%s' has no mismatches.", "ready_o");
        $display("Hint: Total mismatched samples is %1d out of %1d samples\n", stats1.errors, stats1.clocks);
        $display("Simulation finished at %0d ps", $time);
        $display("Mismatches: %1d in %1d samples", stats1.errors, stats1.clocks);
    end

    initial begin
        #2000000
        $display("TIMEOUT");
        $finish();
    end
endmodule
