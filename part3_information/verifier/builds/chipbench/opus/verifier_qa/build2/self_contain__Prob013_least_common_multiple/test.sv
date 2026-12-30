`timescale 1 ps/1 ps
`default_nettype wire

module tb();

    reg clk = 1'b0;

    logic rst_n;
    logic [7:0] A;
    logic [7:0] B;
    logic vld_in;
    wire [15:0] lcm_out_ref;
    wire [15:0] lcm_out_dut;
    wire [7:0] mcd_out_ref;
    wire [7:0] mcd_out_dut;
    wire vld_out_ref;
    wire vld_out_dut;

    // number of subtraction steps needed for (a, b)
    function automatic int nsub(input int a, input int b);
        int k;
        k = 0;
        while (a != b) begin
            if (a > b) a = a - b; else b = b - a;
            k++;
        end
        nsub = k;
    endfunction
    // One request accepted by an idle unit at edge L.  During the computation (edges L+1 .. L+k+1)
    // further requests are presented ("nbusy" of them on average; operands may be 0) and must be ignored.
    // vld_out rises at edge L+k+2; vld_in stays low at L+k+2 and L+k+3 and for "gap" more edges.
    task automatic req(input logic [7:0] a, input logic [7:0] b, input int nbusy, input int gap);
        int k;
        k = nsub(a, b);
        @(posedge clk) begin A <= a; B <= b; vld_in <= 1'b1; end
        for (int j = 1; j <= k + 3 + gap; j++) begin
            @(posedge clk);
            if (j <= k + 1 && nbusy > 0 && $urandom_range(0, k + 1) < nbusy) begin
                vld_in <= 1'b1;
                A <= ($urandom_range(0, 4) == 0) ? 8'd0 : 8'($urandom);
                B <= ($urandom_range(0, 4) == 0) ? 8'd0 : 8'($urandom);
            end else begin
                vld_in <= 1'b0;
                A <= $urandom; B <= $urandom;
            end
        end
    endtask
    function automatic logic [7:0] rnz();
        case ($urandom_range(0, 5))
            0: rnz = $urandom_range(1, 15);
            1: rnz = 8'd255 - $urandom_range(0, 5);
            2: rnz = 8'd1 << $urandom_range(0, 7);
            default: rnz = $urandom_range(1, 255);
        endcase
    endfunction

    RefModule good1 (
        .clk(clk),
        .rst_n(rst_n),
        .A(A),
        .B(B),
        .vld_in(vld_in),
        .lcm_out(lcm_out_ref),
        .mcd_out(mcd_out_ref),
        .vld_out(vld_out_ref) );

    TopModule top_module1 (
        .clk(clk),
        .rst_n(rst_n),
        .A(A),
        .B(B),
        .vld_in(vld_in),
        .lcm_out(lcm_out_dut),
        .mcd_out(mcd_out_dut),
        .vld_out(vld_out_dut) );

    int clocks = 0;
    int errors = 0;
    int errors_lcm_out = 0;
    int errortime_lcm_out = 0;
    int errors_mcd_out = 0;
    int errortime_mcd_out = 0;
    int errors_vld_out = 0;
    int errortime_vld_out = 0;

    task automatic do_sample();
        bit mm;
        mm = 0;
        if ((vld_out_ref === 1'b1) && (lcm_out_ref !== (lcm_out_ref ^ lcm_out_dut ^ lcm_out_ref))) begin
            if (errors_lcm_out == 0) errortime_lcm_out = $time;
            errors_lcm_out++;
            mm = 1;
        end
        if ((vld_out_ref === 1'b1) && (mcd_out_ref !== (mcd_out_ref ^ mcd_out_dut ^ mcd_out_ref))) begin
            if (errors_mcd_out == 0) errortime_mcd_out = $time;
            errors_mcd_out++;
            mm = 1;
        end
        if (vld_out_ref !== (vld_out_ref ^ vld_out_dut ^ vld_out_ref)) begin
            if (errors_vld_out == 0) errortime_vld_out = $time;
            errors_vld_out++;
            mm = 1;
        end
        clocks++;
        if (mm) errors++;
    endtask

    // Clock generation; all outputs are sampled 1 ps before every edge (both edges)
    // of the sampling clock(s), so the sample sees the settled pre-edge values.
    initial begin forever begin #4; do_sample(); #1 clk = ~clk; end end

    initial begin
        rst_n = 1; A = 0; B = 0; vld_in = 0;
        #1 rst_n = 0;
        repeat (2) @(posedge clk);
        #2 rst_n = 1;
        repeat (2) @(posedge clk);
        req(8'd12, 8'd18, 0, 0);
        req(8'd7, 8'd7, 0, 0);
        req(8'd1, 8'd1, 0, 1);
        req(8'd17, 8'd13, 0, 0);
        req(8'd255, 8'd1, 0, 0);
        req(8'd1, 8'd255, 3, 0);
        req(8'd255, 8'd255, 0, 0);
        req(8'd128, 8'd64, 1, 2);
        req(8'd200, 8'd150, 2, 0);
        req(8'd255, 8'd254, 5, 0);
        req(8'd16, 8'd240, 0, 5);
        req(8'd221, 8'd187, 1, 0);
        // asynchronous reset in the middle of a computation
        @(posedge clk) begin A <= 8'd250; B <= 8'd3; vld_in <= 1'b1; end
        @(posedge clk) vld_in <= 1'b0;
        repeat (20) @(posedge clk);
        #2 rst_n = 0;
        repeat (2) @(posedge clk);
        #2 rst_n = 1;
        repeat (2) @(posedge clk);
        // random requests
        repeat (150) begin
            logic [7:0] a, b;
            a = rnz(); b = ($urandom_range(0, 5) == 0) ? a : rnz();
            req(a, b, ($urandom_range(0, 1)) ? $urandom_range(1, 4) : 0, ($urandom_range(0, 1)) ? 0 : $urandom_range(0, 6));
        end
        // reset right after a vld_out pulse was raised
        @(posedge clk) begin A <= 8'd6; B <= 8'd4; vld_in <= 1'b1; end
        @(posedge clk) vld_in <= 1'b0;
        repeat (4) @(posedge clk);       // vld_out rises at this edge (k = 2)
        #2 rst_n = 0;
        @(negedge clk); #2 rst_n = 1;
        repeat (2) @(posedge clk);
        req(8'd9, 8'd6, 0, 2);
        #1 $finish;
    end

    final begin
        if (errors_lcm_out) $display("Hint: Output '%s' has %0d mismatches. First mismatch occurred at time %0d.", "lcm_out", errors_lcm_out, errortime_lcm_out);
        else $display("Hint: Output '%s' has no mismatches.", "lcm_out");
        if (errors_mcd_out) $display("Hint: Output '%s' has %0d mismatches. First mismatch occurred at time %0d.", "mcd_out", errors_mcd_out, errortime_mcd_out);
        else $display("Hint: Output '%s' has no mismatches.", "mcd_out");
        if (errors_vld_out) $display("Hint: Output '%s' has %0d mismatches. First mismatch occurred at time %0d.", "vld_out", errors_vld_out, errortime_vld_out);
        else $display("Hint: Output '%s' has no mismatches.", "vld_out");
        $display("Hint: Total mismatched samples is %1d out of %1d samples\n", errors, clocks);
        $display("Simulation finished at %0d ps", $time);
        $display("Mismatches: %1d in %1d samples", errors, clocks);
    end

    // timeout guard (only reached if the stimulus never finishes)
    initial begin
        #50000000;
        $display("TIMEOUT");
        $finish();
    end

endmodule
