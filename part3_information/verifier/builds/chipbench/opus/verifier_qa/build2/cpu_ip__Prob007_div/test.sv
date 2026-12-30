`timescale 1 ps/1 ps
`default_nettype wire

module tb();

    reg clk = 1'b0;

    logic rst;
    logic signed_div_i;
    logic [31:0] opdata1_i;
    logic [31:0] opdata2_i;
    logic start_i;
    logic annul_i;
    wire [63:0] result_o_ref;
    wire [63:0] result_o_dut;
    wire ready_o_ref;
    wire ready_o_dut;

    function automatic logic [31:0] rv();
        case ($urandom_range(0, 11))
            0: rv = 32'h80000000;
            1: rv = 32'hFFFFFFFF;
            2: rv = 32'h7FFFFFFF;
            3: rv = $urandom_range(1, 20);
            4: rv = 32'h0 - $urandom_range(1, 20);
            5: rv = $urandom >> $urandom_range(0, 31);
            6: rv = 32'h0 - ($urandom >> $urandom_range(0, 31));
            default: rv = $urandom;
        endcase
    endfunction

    // One division request.  E0 is the edge that samples start_i=1 (idle unit).
    //   annul_at : 0 = none, else index j (1..33) of the edge that samples annul_i=1
    //   drop_lo..drop_hi : edges (relative to E0) that sample start_i=0 (0 = none)
    //   hold     : extra edges after the result edge with start_i still 1
    //   scramble : change operands / signed_div_i on every edge after E0 up to the edge before the result
    //   gap      : idle edges (start_i=0) afterwards (besides the edge that samples start_i=0)
    task automatic div_op(input bit sgn, input logic [31:0] a, input logic [31:0] b, input int annul_at,
                          input int drop_lo, input int drop_hi, input int hold, input bit scramble, input int gap);
        int lat, last;
        bit avoid;
        // Corner not graded: unsigned at the start edge, signed at the sign edge and an unsigned
        // remainder >= 2^31 (the prompt and an OpenMIPS-style dividend[64] test disagree only there).
        avoid = (!sgn && b != 32'd0 && (a % b) >= 32'h80000000);
        lat  = (b == 32'd0) ? 2 : 34;
        last = (annul_at != 0) ? annul_at : lat + hold;
        @(posedge clk);
        start_i <= 1'b1; annul_i <= 1'b0; signed_div_i <= sgn; opdata1_i <= a; opdata2_i <= b;
        for (int j = 0; j < last; j++) begin
            @(posedge clk);            // edge E(j); the values set here are sampled at E(j+1)
            if (scramble && (j + 1) < lat) begin
                opdata1_i <= rv(); opdata2_i <= rv();
                signed_div_i <= (avoid && (j + 1) == lat - 1) ? 1'b0 : 1'($urandom);
            end
            start_i <= !((j + 1) >= drop_lo && (j + 1) <= drop_hi);
            annul_i <= ((j + 1) == annul_at);
        end
        @(posedge clk);
        start_i <= 1'b0; annul_i <= 1'b0;
        if ($urandom_range(0, 1)) begin opdata1_i <= rv(); opdata2_i <= rv(); signed_div_i <= $urandom; end
        repeat (gap) @(posedge clk);
    endtask

    RefModule good1 (
        .clk(clk),
        .rst(rst),
        .signed_div_i(signed_div_i),
        .opdata1_i(opdata1_i),
        .opdata2_i(opdata2_i),
        .start_i(start_i),
        .annul_i(annul_i),
        .result_o(result_o_ref),
        .ready_o(ready_o_ref) );

    TopModule top_module1 (
        .clk(clk),
        .rst(rst),
        .signed_div_i(signed_div_i),
        .opdata1_i(opdata1_i),
        .opdata2_i(opdata2_i),
        .start_i(start_i),
        .annul_i(annul_i),
        .result_o(result_o_dut),
        .ready_o(ready_o_dut) );

    int clocks = 0;
    int errors = 0;
    int errors_result_o = 0;
    int errortime_result_o = 0;
    int errors_ready_o = 0;
    int errortime_ready_o = 0;

    task automatic do_sample();
        bit mm;
        mm = 0;
        if (result_o_ref !== (result_o_ref ^ result_o_dut ^ result_o_ref)) begin
            if (errors_result_o == 0) errortime_result_o = $time;
            errors_result_o++;
            mm = 1;
        end
        if (ready_o_ref !== (ready_o_ref ^ ready_o_dut ^ ready_o_ref)) begin
            if (errors_ready_o == 0) errortime_ready_o = $time;
            errors_ready_o++;
            mm = 1;
        end
        clocks++;
        if (mm) errors++;
    endtask

    // Clock generation; all outputs are sampled 1 ps before every edge (both edges)
    // of the sampling clock(s), so the sample sees the settled pre-edge values.
    initial begin forever begin #4; do_sample(); #1 clk = ~clk; end end

    initial begin
        rst = 1; signed_div_i = 0; opdata1_i = 0; opdata2_i = 0; start_i = 0; annul_i = 0;
        repeat (3) @(posedge clk);
        @(posedge clk) rst <= 0;
        repeat (2) @(posedge clk);
        // ---- directed unsigned
        div_op(0, 32'd100, 32'd7, 0, 0, 0, 0, 0, 1);
        div_op(0, 32'hFFFFFFFF, 32'd1, 0, 0, 0, 2, 0, 1);
        div_op(0, 32'hFFFFFFFF, 32'hFFFFFFFF, 0, 0, 0, 0, 0, 0);
        div_op(0, 32'd5, 32'd10, 0, 0, 0, 1, 0, 0);
        div_op(0, 32'h80000000, 32'd3, 0, 0, 0, 0, 0, 2);
        div_op(0, 32'hDEADBEEF, 32'h00001234, 0, 0, 0, 0, 0, 0);
        div_op(0, 32'd0, 32'd5, 0, 0, 0, 0, 0, 0);
        div_op(0, 32'hFFFFFFFF, 32'h80000001, 0, 0, 0, 0, 0, 0);
        div_op(0, 32'hF0000000, 32'hF0000001, 0, 0, 0, 0, 0, 0);
        // ---- directed signed (all sign combinations, extremes)
        div_op(1, -32'sd100, 32'd7, 0, 0, 0, 0, 0, 0);
        div_op(1, 32'd100, -32'sd7, 0, 0, 0, 0, 0, 0);
        div_op(1, -32'sd100, -32'sd7, 0, 0, 0, 0, 0, 0);
        div_op(1, -32'sd7, 32'd100, 0, 0, 0, 0, 0, 0);
        div_op(1, 32'h80000000, 32'hFFFFFFFF, 0, 0, 0, 0, 0, 0);
        div_op(1, 32'h80000000, 32'd1, 0, 0, 0, 0, 0, 0);
        div_op(1, 32'h80000000, 32'h80000000, 0, 0, 0, 0, 0, 0);
        div_op(1, 32'h7FFFFFFF, 32'h80000000, 0, 0, 0, 0, 0, 0);
        div_op(1, 32'hFFFFFFFF, 32'd1, 0, 0, 0, 0, 0, 0);
        div_op(1, 32'd0, -32'sd3, 0, 0, 0, 0, 0, 0);
        // unsigned treatment of negative-looking operands
        div_op(0, -32'sd100, 32'd7, 0, 0, 0, 0, 0, 0);
        // ---- divide by zero (result 0, ready on the 2nd edge)
        div_op(0, 32'd1234, 32'd0, 0, 0, 0, 0, 0, 0);
        div_op(1, -32'sd1234, 32'd0, 0, 0, 0, 3, 0, 1);
        div_op(0, 32'd77, 32'd0, 0, 2, 2, 0, 0, 0);     // start dropped at the result edge: discarded
        div_op(1, 32'd77, 32'd0, 0, 1, 1, 0, 0, 0);     // start low at E1: ignored
        // ---- result held while start stays 1 (operands change meanwhile)
        div_op(0, 32'd1000000, 32'd333, 0, 0, 0, 8, 0, 0);
        // ---- start dropped at the result edge: result discarded
        div_op(0, 32'd1000, 32'd3, 0, 34, 34, 0, 0, 0);
        div_op(1, -32'sd1000, 32'd3, 0, 34, 34, 0, 0, 3);
        // ---- start dropped mid-computation (ignored)
        div_op(0, 32'd123456, 32'd789, 0, 5, 9, 0, 0, 0);
        div_op(1, -32'sd123456, 32'd789, 0, 1, 33, 1, 0, 0);
        div_op(0, 32'd99, 32'd9, 0, 33, 33, 0, 0, 0);
        // ---- annul at several points
        div_op(0, 32'd5000, 32'd7, 1, 0, 0, 0, 0, 0);
        div_op(1, -32'sd5000, 32'd7, 17, 0, 0, 0, 0, 1);
        div_op(0, 32'd5000, 32'd7, 33, 0, 0, 0, 0, 0);
        div_op(0, 32'd5000, 32'd7, 32, 0, 0, 0, 0, 2);
        // ---- annul with start kept high: a new division starts on the next edge
        @(posedge clk); start_i <= 1; signed_div_i <= 0; opdata1_i <= 32'd4444; opdata2_i <= 32'd11;
        repeat (10) @(posedge clk);
        annul_i <= 1;
        @(posedge clk); annul_i <= 0; opdata1_i <= 32'd9999; opdata2_i <= 32'd13; signed_div_i <= 0;
        repeat (34) @(posedge clk);
        repeat (2) @(posedge clk);
        start_i <= 0;
        @(posedge clk);
        // ---- immediate restart after a result (start low for exactly one edge)
        div_op(1, 32'h12345678, -32'sd9, 0, 0, 0, 0, 0, 0);
        div_op(1, -32'sd2, 32'd3, 0, 0, 0, 0, 0, 0);
        // ---- signs follow the inputs at the edge before the result
        div_op(1, 32'd700, 32'd30, 0, 0, 0, 0, 1, 0);
        div_op(0, 32'hFFFF0000, 32'h00010001, 0, 0, 0, 0, 1, 0);
        // ---- random section
        repeat (180) begin
            bit sgn, scr;
            logic [31:0] a, b;
            int an, dlo, dhi, hold, gap, lat, r;
            sgn = $urandom; a = rv();
            b = ($urandom_range(0, 11) == 0) ? 32'd0 : rv();
            if (b == 32'd0 && $urandom_range(0, 1)) b = 32'd3;
            lat = (b == 32'd0) ? 2 : 34;
            an = 0; dlo = 0; dhi = 0;
            hold = $urandom_range(0, 3);
            gap = ($urandom_range(0, 2) == 0) ? 0 : $urandom_range(0, 3);
            scr = ($urandom_range(0, 2) != 0);
            r = $urandom_range(0, 9);
            if (r == 0 && b != 32'd0) an = $urandom_range(1, 33);
            else if (r == 1) begin dlo = lat; dhi = lat; hold = 0; end
            else if (r <= 4) begin
                dlo = $urandom_range(1, lat - 1);
                dhi = dlo + $urandom_range(0, 6);
                if (dhi > lat - 1) dhi = lat - 1;
            end
            div_op(sgn, a, b, an, dlo, dhi, hold, scr, gap);
        end
        repeat (3) @(posedge clk);
        #1 $finish;
    end

    final begin
        if (errors_result_o) $display("Hint: Output '%s' has %0d mismatches. First mismatch occurred at time %0d.", "result_o", errors_result_o, errortime_result_o);
        else $display("Hint: Output '%s' has no mismatches.", "result_o");
        if (errors_ready_o) $display("Hint: Output '%s' has %0d mismatches. First mismatch occurred at time %0d.", "ready_o", errors_ready_o, errortime_ready_o);
        else $display("Hint: Output '%s' has no mismatches.", "ready_o");
        $display("Hint: Total mismatched samples is %1d out of %1d samples\n", errors, clocks);
        $display("Simulation finished at %0d ps", $time);
        $display("Mismatches: %1d in %1d samples", errors, clocks);
    end

    // timeout guard (only reached if the stimulus never finishes)
    initial begin
        #20000000;
        $display("TIMEOUT");
        $finish();
    end

endmodule
