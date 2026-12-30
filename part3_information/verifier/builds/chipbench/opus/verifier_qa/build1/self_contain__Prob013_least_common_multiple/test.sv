`timescale 1 ps/1 ps

module tb();

    int errors = 0;
    int errortime = 0;
    int clocks = 0;
    int errors_lcm_out = 0;
    int errortime_lcm_out = 0;
    int errors_mcd_out = 0;
    int errortime_mcd_out = 0;
    int errors_vld_out = 0;
    int errortime_vld_out = 0;

    reg clk = 0;
    initial forever #5 clk = ~clk;

    logic rst_n;
    logic [7:0] A;
    logic [7:0] B;
    logic vld_in;
    logic [15:0] lcm_out_ref;
    logic [15:0] lcm_out_dut;
    logic [7:0] mcd_out_ref;
    logic [7:0] mcd_out_dut;
    logic vld_out_ref;
    logic vld_out_dut;

    function automatic int nsub(input int x, input int y);   // subtraction steps (x, y > 0)
        int k;
        k = 0;
        while (x != y) begin
            if (x > y) x = x - y; else y = y - x;
            k++;
        end
        return k;
    endfunction
    // one accepted request at edge E0; requests arriving during the subtraction steps E1..Ek are
    // ignored (some carry a zero operand); the next request comes at E(k+2+gap)
    task automatic req(input logic [7:0] x, input logic [7:0] y, input int gap);
        int k;
        k = nsub(x, y);
        @(posedge clk) begin vld_in <= 1'b1; A <= x; B <= y; end
        for (int e = 1; e < k + 2 + gap; e++) @(posedge clk) begin
            A <= $urandom;
            B <= ($urandom % 5 == 0) ? 8'd0 : 8'($urandom);
            vld_in <= (e <= k) && ($urandom % 4 == 0);
        end
    endtask
    function automatic logic [7:0] nz();
        logic [7:0] v;
        do v = (($urandom % 3) == 0) ? 8'(1 + $urandom % 16) : 8'($urandom); while (v == 8'd0);
        return v;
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

    wire tb_match = (!(vld_out_ref === 1'b1) || (lcm_out_ref === (lcm_out_ref ^ lcm_out_dut ^ lcm_out_ref))) && (!(vld_out_ref === 1'b1) || (mcd_out_ref === (mcd_out_ref ^ mcd_out_dut ^ mcd_out_ref))) && (vld_out_ref === (vld_out_ref ^ vld_out_dut ^ vld_out_ref));

    always @(posedge clk, negedge clk) begin
        clocks++;
        if (!tb_match) begin
            if (errors == 0) errortime = $time;
            errors++;
        end
        if (!(!(vld_out_ref === 1'b1) || (lcm_out_ref === (lcm_out_ref ^ lcm_out_dut ^ lcm_out_ref)))) begin
            if (errors_lcm_out == 0) errortime_lcm_out = $time;
            errors_lcm_out++;
        end
        if (!(!(vld_out_ref === 1'b1) || (mcd_out_ref === (mcd_out_ref ^ mcd_out_dut ^ mcd_out_ref)))) begin
            if (errors_mcd_out == 0) errortime_mcd_out = $time;
            errors_mcd_out++;
        end
        if (!(vld_out_ref === (vld_out_ref ^ vld_out_dut ^ vld_out_ref))) begin
            if (errors_vld_out == 0) errortime_vld_out = $time;
            errors_vld_out++;
        end
    end

    initial begin
        rst_n <= 1'b0; A <= 8'd0; B <= 8'd0; vld_in <= 1'b0;
        repeat (2) @(posedge clk);
        #2 rst_n = 1'b1;
        @(posedge clk);
        req(8'd12, 8'd18, 3);
        req(8'd18, 8'd12, 4);
        req(8'd7, 8'd7, 3);                  // no subtraction
        req(8'd1, 8'd1, 5);
        req(8'd255, 8'd1, 3);                // 254 subtractions
        req(8'd1, 8'd255, 6);
        req(8'd255, 8'd254, 3);
        req(8'd100, 8'd75, 3);
        req(8'd64, 8'd128, 4);
        req(8'd250, 8'd125, 3);
        req(8'd199, 8'd200, 3);
        req(8'd13, 8'd7, 3);
        // asynchronous reset in the middle of a computation
        @(posedge clk) begin vld_in <= 1'b1; A <= 8'd200; B <= 8'd3; end
        @(posedge clk) vld_in <= 1'b0;
        repeat (10) @(posedge clk);
        #3 rst_n = 1'b0;
        repeat (2) @(posedge clk);
        #3 rst_n = 1'b1;
        @(posedge clk);
        req(8'd36, 8'd48, 3);
        repeat (150) req(nz(), nz(), 3 + $urandom % 4);
        repeat (3) @(posedge clk);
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

    initial begin
        #1000000
        $display("TIMEOUT");
        $finish();
    end

endmodule
