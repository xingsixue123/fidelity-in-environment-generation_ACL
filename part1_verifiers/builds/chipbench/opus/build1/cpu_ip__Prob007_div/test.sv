`timescale 1 ps/1 ps

module tb();
    reg clk = 1'b0;
    initial forever #5 clk = ~clk;

    logic rst;
    logic signed_div_i;
    logic [31:0] opdata1_i;
    logic [31:0] opdata2_i;
    logic start_i;
    logic annul_i;
    wire  [63:0] result_o_ref;
    wire  [63:0] result_o_dut;
    wire  ready_o_ref;
    wire  ready_o_dut;

    reg chk_en = 1'b1;   // sampling enable (stimulus may clear it, e.g. while an unspecified-type reset is active)
    integer errors = 0, samples = 0;
    integer err_result_o = 0, errt_result_o = 0;
    integer err_ready_o = 0, errt_ready_o = 0;

    RefModule  good1 (
        .clk(clk),
        .rst(rst),
        .signed_div_i(signed_div_i),
        .opdata1_i(opdata1_i),
        .opdata2_i(opdata2_i),
        .start_i(start_i),
        .annul_i(annul_i),
        .result_o(result_o_ref),
        .ready_o(ready_o_ref) );

    TopModule  top_module1 (
        .clk(clk),
        .rst(rst),
        .signed_div_i(signed_div_i),
        .opdata1_i(opdata1_i),
        .opdata2_i(opdata2_i),
        .start_i(start_i),
        .annul_i(annul_i),
        .result_o(result_o_dut),
        .ready_o(ready_o_dut) );

    task automatic tb_sample;
        bit bad;
        bad = 1'b0;
        if (chk_en) begin
            samples = samples + 1;
            if (result_o_ref !== (result_o_ref ^ result_o_dut ^ result_o_ref)) begin   // reference X bits = don't care
                if (err_result_o == 0) errt_result_o = $time;
                err_result_o = err_result_o + 1;
                bad = 1'b1;
            end
            if (ready_o_ref !== (ready_o_ref ^ ready_o_dut ^ ready_o_ref)) begin   // reference X bits = don't care
                if (err_ready_o == 0) errt_ready_o = $time;
                err_ready_o = err_ready_o + 1;
                bad = 1'b1;
            end
            if (bad) errors = errors + 1;
        end
    endtask

    always @(posedge clk) begin #2 tb_sample; end
    always @(negedge clk) begin #2 tb_sample; end

    // reset type is not specified: outputs are not compared while rst is 1
    task automatic tb_reset(input integer ncyc);
        @(negedge clk); rst = 1'b1; chk_en = 1'b0; start_i = 0; annul_i = 0;
        repeat (ncyc) @(negedge clk);
        rst = 1'b0; chk_en = 1'b1;
    endtask
    task automatic wait_ready;
        integer w;
        w = 0;
        while (ready_o_ref !== 1'b1 && w < 100) begin @(negedge clk); w = w + 1; end
    endtask
    task automatic idle(input integer n);
        repeat (n) begin
            @(negedge clk); start_i = 1'b0;
            annul_i = ($urandom % 3 == 0);          // annul while idle and not starting: no effect
            opdata1_i = $urandom; opdata2_i = $urandom; signed_div_i = $urandom;
        end
        @(negedge clk); annul_i = 1'b0;
    endtask
    // kind 0: normal, 1: start low on the result edge (discard), 2: start glitches low mid-calculation,
    // 3: annul mid-calculation (then restart or stop), 4: operands change mid-calculation
    // (signs are taken at the edge before ready rises)
    task automatic txn(input integer kind, input [31:0] x, input [31:0] y, input bit sg);
        integer k, hold;
        start_i = 1'b1; opdata1_i = x; opdata2_i = y; signed_div_i = sg; annul_i = 1'b0;   // at a negedge (n0)
        if (y == 32'd0) begin
            if (kind == 1) begin repeat (2) @(negedge clk); start_i = 1'b0; @(negedge clk); end
            else wait_ready;
        end else begin
            case (kind)
                1: begin repeat (34) @(negedge clk); start_i = 1'b0; @(negedge clk); end
                2: begin
                    repeat (2 + $urandom % 28) @(negedge clk);
                    start_i = 1'b0; repeat (1 + $urandom % 3) @(negedge clk); start_i = 1'b1;
                    wait_ready;
                end
                3: begin
                    k = 1 + $urandom % 33;
                    if ($urandom % 3 == 0) k = ($urandom % 2) ? 1 : 33;
                    repeat (k) @(negedge clk);
                    annul_i = 1'b1; @(negedge clk); annul_i = 1'b0;      // annul sampled at edge E_k
                    if ($urandom % 2) begin start_i = 1'b1; wait_ready; end // still requesting: restarts
                    else start_i = 1'b0;
                end
                4: begin
                    repeat (1 + $urandom % 33) @(negedge clk);
                    opdata1_i = ($urandom % 2) ? ~x + 1 : $urandom;
                    opdata2_i = ($urandom % 2) ? ~y + 1 : $urandom;
                    if ($urandom % 3 == 0) signed_div_i = 1'b0;   // only 1 -> 0 (see DECISIONS)
                    wait_ready;
                end
                default: wait_ready;
            endcase
        end
        // hold start (ignored while the result is shown, new operands ignored too)
        hold = $urandom % 4;
        repeat (hold) begin @(negedge clk); opdata1_i = $urandom; opdata2_i = $urandom; signed_div_i = $urandom; end
        @(negedge clk); start_i = 1'b0;
    endtask

    initial begin : stimulus

        integer k, kind;
        reg [31:0] x, y;
        reg [31:0] corner [0:9];
        corner[0] = 32'h0; corner[1] = 32'h1; corner[2] = 32'hFFFFFFFF; corner[3] = 32'h80000000; corner[4] = 32'h7FFFFFFF;
        corner[5] = 32'h2; corner[6] = 32'hFFFFFFFE; corner[7] = 32'h12345678; corner[8] = 32'hEDCBA988; corner[9] = 32'h00010000;
        chk_en = 1'b0; rst = 1'b1; start_i = 0; annul_i = 0; signed_div_i = 0; opdata1_i = 0; opdata2_i = 0;
        repeat (3) @(negedge clk);
        rst = 1'b0; chk_en = 1'b1;
        idle(2);
        txn(0, 32'd100, 32'd7, 0); idle(1);
        txn(0, -32'sd100, 32'd7, 1); idle(1);
        txn(0, 32'd100, -32'sd7, 1); idle(1);
        txn(0, -32'sd100, -32'sd7, 1); idle(1);
        txn(0, -32'sd100, 32'd7, 0); idle(1);
        txn(0, 32'd5, 32'd0, 0); idle(1);                // division by zero: ready after 2 edges, result 0
        txn(0, 32'hFFFFFFFF, 32'd0, 1); idle(1);
        txn(1, 32'd77, 32'd5, 0); idle(1);               // result discarded
        txn(1, 32'd77, 32'd0, 0); idle(1);
        // back-to-back: start_i low for exactly one edge between operations
        txn(0, 32'd1000, 32'd3, 0); txn(0, 32'd999, 32'd10, 1); txn(0, 32'd12, 32'd0, 0); idle(1);
        for (k = 0; k < 100; k = k + 1) begin
            x = corner[k / 10]; y = corner[k % 10];
            txn(0, x, y, k % 2);
            if (k % 3 == 0) idle(1 + $urandom % 2);
        end
        for (k = 0; k < 500; k = k + 1) begin
            x = $urandom; y = $urandom;
            case ($urandom % 6)
                0: y = $urandom % 16;
                1: x = $urandom % 1000;
                2: y = x;
                3: y = -($urandom % 16);
                default: ;
            endcase
            if ($urandom % 10 == 0) y = 0;
            kind = $urandom % 9;
            if (kind > 4) kind = 0;
            txn(kind, x, y, $urandom);
            if ($urandom % 2) idle($urandom % 3);
            if (k % 120 == 77) begin
                // reset in the middle of a calculation
                start_i = 1; opdata1_i = $urandom; opdata2_i = 3; @(negedge clk);
                repeat (10) @(negedge clk);
                tb_reset(2);
            end
        end
        idle(3);
        #1 $finish;
    end

    final begin
        if (err_result_o) $display("Hint: Output '%s' has %0d mismatches. First mismatch occurred at time %0d.", "result_o", err_result_o, errt_result_o);
        else $display("Hint: Output '%s' has no mismatches.", "result_o");
        if (err_ready_o) $display("Hint: Output '%s' has %0d mismatches. First mismatch occurred at time %0d.", "ready_o", err_ready_o, errt_ready_o);
        else $display("Hint: Output '%s' has no mismatches.", "ready_o");
        $display("Hint: Total mismatched samples is %1d out of %1d samples\n", errors, samples);
        $display("Simulation finished at %0d ps", $time);
        $display("Mismatches: %1d in %1d samples", errors, samples);
    end

    initial begin
        #50000000
        $display("TIMEOUT");
        $finish();
    end

endmodule
