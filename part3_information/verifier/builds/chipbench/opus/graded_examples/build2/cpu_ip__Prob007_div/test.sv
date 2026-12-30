`timescale 1 ps/1 ps

// Iterative divider (OpenMIPS style). Synchronous design: inputs change 1 time unit
// after each posedge, outputs (result_o, ready_o) compared at every negedge and 1 unit before every posedge.
// Stimulus constraints (behaviour outside them is not specified / differs between
// accepted designs and is therefore never exercised):
//  - operands and signed_div_i stay stable from the start edge E0 up to edge E33;
//  - annul_i is only asserted while idle or on calculation edges E1..E33 of a
//    division with non-zero divisor (never on E34, never while the result is shown,
//    never during a divide-by-zero operation);
//  - the dividend magnitude is below 2^31 (unsigned: opdata1_i[31]=0; signed:
//    opdata1_i != 32'h80000000).
module tb();

    reg clk = 0;
    initial forever #5 clk = ~clk;

    logic        rst, signed_div_i, start_i, annul_i;
    logic [31:0] opdata1_i, opdata2_i;
    wire  [63:0] result_o_ref, result_o_dut;
    wire         ready_o_ref, ready_o_dut;

    RefModule good1 (.clk(clk), .rst(rst), .signed_div_i(signed_div_i), .opdata1_i(opdata1_i),
        .opdata2_i(opdata2_i), .start_i(start_i), .annul_i(annul_i), .result_o(result_o_ref), .ready_o(ready_o_ref));
    TopModule top_module1 (.clk(clk), .rst(rst), .signed_div_i(signed_div_i), .opdata1_i(opdata1_i),
        .opdata2_i(opdata2_i), .start_i(start_i), .annul_i(annul_i), .result_o(result_o_dut), .ready_o(ready_o_dut));

    int errors = 0, errortime = 0, samples = 0;
    int e_res = 0, t_res = 0, e_rdy = 0, t_rdy = 0;
    int n_results = 0;

    // outputs are sampled at every negedge and 1 time unit before every posedge
    event tb_sample_ev;
    always @(negedge clk) begin -> tb_sample_ev; #4 -> tb_sample_ev; end
    always @(tb_sample_ev) begin
        samples++;
        if ({result_o_ref, ready_o_ref} !== ({result_o_ref, ready_o_ref} ^ {result_o_dut, ready_o_dut} ^ {result_o_ref, ready_o_ref})) begin
            if (errors == 0) errortime = $time;
            errors++;
        end
        if (result_o_ref !== (result_o_ref ^ result_o_dut ^ result_o_ref)) begin if (e_res == 0) t_res = $time; e_res++; end
        if (ready_o_ref !== (ready_o_ref ^ ready_o_dut ^ ready_o_ref)) begin if (e_rdy == 0) t_rdy = $time; e_rdy++; end
        if (ready_o_ref === 1'b1) n_results++;
    end

    // ---------------- legal operand generation ----------------
    function automatic logic [31:0] gen_op2(input logic s);
        int r;
        r = $urandom_range(0, 99);
        if (r < 8)       return 32'd0;
        else if (r < 14) return 32'd1;
        else if (r < 20) return 32'hFFFF_FFFF;                 // -1 / max unsigned
        else if (r < 25) return 32'h8000_0000;
        else if (r < 30) return 32'h8000_0001;
        else if (r < 45) return $urandom_range(2, 100);
        else if (r < 55) return -$urandom_range(2, 100);
        else if (r < 70) return $urandom & 32'h0000_FFFF;
        else             return $urandom;
    endfunction

    function automatic logic [31:0] gen_op1(input logic s, input logic [31:0] d);
        int r;
        logic [31:0] v;
        r = $urandom_range(0, 99);
        if (r < 5)       v = 32'd0;
        else if (r < 10) v = d;                                // equal operands
        else if (r < 15) v = -d;
        else if (r < 20) v = 32'h7FFF_FFFF;
        else if (r < 35) v = $urandom_range(0, 1000);
        else if (r < 50) v = -$urandom_range(1, 1000);
        else             v = $urandom;
        if (!s) v[31] = 1'b0;                                  // unsigned: dividend < 2^31
        else if (v == 32'h8000_0000) v = 32'h8000_0001;        // signed: |dividend| < 2^31
        return v;
    endfunction

    task automatic new_operands;
        logic s;
        logic [31:0] d;
        s = $urandom;
        d = gen_op2(s);
        signed_div_i = s;
        opdata2_i    = d;
        opdata1_i    = gen_op1(s, d);
    endtask

    // ---------------- directed transactions ----------------
    // Called right after a posedge (+1); the values are sampled at the next edge E0.
    // drop_at : edge index at which start_i is sampled 0 (0 = never inside the op)
    // drop_len: number of consecutive edges with start_i = 0 starting at drop_at
    // annul_at: edge index (1..33) at which annul_i is sampled 1 (0 = none)
    // hold    : number of edges ready_o is held after it rises
    task automatic do_div(input logic s, input logic [31:0] a, input logic [31:0] b,
                          input int drop_at, input int drop_len, input int annul_at, input int hold);
        int last, k;
        last = (b == 32'd0) ? 2 : 34;
        signed_div_i = s; opdata1_i = a; opdata2_i = b; start_i = 1; annul_i = 0;
        k = 0;
        while (k < last) begin
            @(posedge clk); #1;                                 // now after edge E_k
            start_i = !(drop_at != 0 && (k + 1) >= drop_at && (k + 1) < drop_at + drop_len);
            annul_i = (annul_at != 0 && (k + 1) == annul_at);
            if (annul_at != 0 && k == annul_at) begin           // after the annul edge
                annul_i = 0; start_i = 0;
                k = last;
            end
            k++;
        end
        if (annul_at == 0) begin
            repeat (hold) begin @(posedge clk); #1; end
            start_i = 0;
            if ($urandom_range(0, 1)) begin                    // operands may change after E33
                opdata1_i = $urandom; opdata2_i = $urandom; signed_div_i = $urandom;
            end
        end
        @(posedge clk); #1;
    endtask

    task automatic idle(input int n);
        repeat (n) begin
            start_i = 0; annul_i = $urandom_range(0, 3) == 0;
            opdata1_i = $urandom; opdata2_i = $urandom; signed_div_i = $urandom;
            @(posedge clk); #1;
        end
        annul_i = 0;
    endtask

    // ---------------- constrained random, driven by the reference state ----------------
    task automatic random_cycles(input int n);
        repeat (n) begin
            logic [1:0] st;
            logic [5:0] cnt;
            logic       zd;
            st = good1.state; cnt = good1.cnt; zd = good1.zero_div;
            annul_i = 0;
            rst = ($urandom_range(0, 399) == 0);
            if (st == 2'd0) begin                               // idle
                start_i = ($urandom_range(0, 99) < 40);
                annul_i = start_i && ($urandom_range(0, 99) < 10);
                new_operands();
            end else if (st == 2'd1) begin                      // busy
                start_i = ($urandom_range(0, 99) < 96) ? 1'b1 : 1'b0;
                if (!zd && cnt <= 6'd32) annul_i = ($urandom_range(0, 99) < 2);
                if (cnt >= 6'd33 && $urandom_range(0, 1)) begin // operands free after E33
                    opdata1_i = $urandom; opdata2_i = $urandom; signed_div_i = $urandom;
                end
            end else begin                                      // result shown
                start_i = ($urandom_range(0, 99) < 70);
                opdata1_i = $urandom; opdata2_i = $urandom; signed_div_i = $urandom;
            end
            @(posedge clk); #1;
        end
        rst = 0;
    endtask

    initial begin
        rst = 1; signed_div_i = 0; opdata1_i = 0; opdata2_i = 0; start_i = 0; annul_i = 0;
        repeat (3) @(posedge clk);
        #1 rst = 0;
        idle(2);
        // plain unsigned / signed divisions, all sign combinations
        do_div(0, 32'd100, 32'd7, 0, 0, 0, 0);
        do_div(0, 32'd7, 32'd100, 0, 0, 0, 2);
        do_div(0, 32'h7FFF_FFFF, 32'd1, 0, 0, 0, 1);
        do_div(0, 32'h7FFF_FFFF, 32'hFFFF_FFFF, 0, 0, 0, 1);
        do_div(0, 32'h1234_5678, 32'h8000_0001, 0, 0, 0, 0);
        do_div(1, 32'd100, 32'd7, 0, 0, 0, 1);
        do_div(1, -32'd100, 32'd7, 0, 0, 0, 1);
        do_div(1, 32'd100, -32'd7, 0, 0, 0, 1);
        do_div(1, -32'd100, -32'd7, 0, 0, 0, 1);
        do_div(1, -32'd7, 32'd100, 0, 0, 0, 0);
        do_div(1, 32'h7FFF_FFFF, 32'h8000_0000, 0, 0, 0, 0);
        do_div(1, 32'h8000_0001, 32'hFFFF_FFFF, 0, 0, 0, 0);
        do_div(1, -32'd5, 32'hFFFF_FFFF, 0, 0, 0, 3);
        do_div(0, 32'd5, 32'hFFFF_FFFF, 0, 0, 0, 0);
        idle(3);
        // divide by zero
        do_div(0, 32'd1234, 32'd0, 0, 0, 0, 0);
        do_div(1, -32'd1234, 32'd0, 0, 0, 0, 3);
        do_div(1, 32'd0, 32'd0, 2, 1, 0, 0);                   // start dropped at E2: discarded
        do_div(0, 32'd99, 32'd0, 1, 1, 0, 0);                  // dropped at E1 only: still produced
        idle(2);
        // start dropped exactly when the result would appear (E34): discarded
        do_div(0, 32'd1000, 32'd3, 34, 1, 0, 0);
        idle(1);
        do_div(1, -32'd1000, 32'd3, 34, 3, 0, 0);
        // start dropped in the middle of the calculation but back before E34
        do_div(0, 32'd5000, 32'd13, 5, 10, 0, 1);
        do_div(1, -32'd5000, 32'd13, 33, 1, 0, 0);
        do_div(1, 32'd77, -32'd5, 1, 30, 0, 2);
        // annul on the first and last calculation edges and in between
        do_div(0, 32'd5000, 32'd13, 0, 0, 1, 0);
        do_div(0, 32'd5000, 32'd13, 0, 0, 33, 0);
        do_div(1, -32'd5000, 32'd13, 0, 0, 17, 0);
        do_div(1, -32'd5000, 32'd13, 0, 0, 32, 0);
        idle(2);
        // annul while idle blocks a start
        start_i = 1; annul_i = 1; opdata1_i = 50; opdata2_i = 5; signed_div_i = 0;
        @(posedge clk); #1;
        @(posedge clk); #1;
        annul_i = 0; start_i = 0;
        @(posedge clk); #1;
        // back-to-back: a new start right after the result was released
        do_div(0, 32'd81, 32'd9, 0, 0, 0, 0);
        do_div(0, 32'd82, 32'd9, 0, 0, 0, 0);
        // reset in the middle of a calculation and while the result is shown
        signed_div_i = 0; opdata1_i = 32'd999; opdata2_i = 32'd10; start_i = 1;
        repeat (10) begin @(posedge clk); #1; end
        rst = 1; @(posedge clk); #1; rst = 0; start_i = 0;
        @(posedge clk); #1;
        do_div(0, 32'd999, 32'd10, 0, 0, 0, 0);
        signed_div_i = 0; opdata1_i = 32'd999; opdata2_i = 32'd11; start_i = 1;
        repeat (36) begin @(posedge clk); #1; end
        rst = 1; @(posedge clk); #1; @(posedge clk); #1; rst = 0; start_i = 0;
        @(posedge clk); #1;
        // many plain divisions with random legal operands
        repeat (120) begin
            logic s; logic [31:0] a, b;
            s = $urandom; b = gen_op2(s); a = gen_op1(s, b);
            do_div(s, a, b, 0, 0, 0, $urandom_range(0, 2));
        end
        // constrained random protocol traffic
        random_cycles(20000);
        start_i = 0; annul_i = 0;
        repeat (3) @(posedge clk);
        @(negedge clk);
        #1 $finish;
    end

    final begin
        if (e_res) $display("Hint: Output '%s' has %0d mismatches. First mismatch occurred at time %0d.", "result_o", e_res, t_res);
        else $display("Hint: Output '%s' has no mismatches.", "result_o");
        if (e_rdy) $display("Hint: Output '%s' has %0d mismatches. First mismatch occurred at time %0d.", "ready_o", e_rdy, t_rdy);
        else $display("Hint: Output '%s' has no mismatches.", "ready_o");
        $display("Hint: %0d samples with ready_o=1 in the reference", n_results);
        $display("Hint: Total mismatched samples is %1d out of %1d samples\n", errors, samples);
        $display("Simulation finished at %0d ps", $time);
        $display("Mismatches: %1d in %1d samples", errors, samples);
    end

    initial begin
        #100000000
        $display("TIMEOUT");
        $finish();
    end

endmodule
