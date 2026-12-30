`timescale 1 ps/1 ps

module tb();

    int errors = 0;
    int errortime = 0;
    int clocks = 0;
    int errors_result_o = 0;
    int errortime_result_o = 0;
    int errors_ready_o = 0;
    int errortime_ready_o = 0;

    reg clk = 0;
    initial forever #5 clk = ~clk;

    logic rst;
    logic signed_div_i;
    logic [31:0] opdata1_i;
    logic [31:0] opdata2_i;
    logic start_i;
    logic annul_i;
    logic [63:0] result_o_ref;
    logic [63:0] result_o_dut;
    logic ready_o_ref;
    logic ready_o_dut;

    // One division request.  The edge sampling the first start_i=1 is E0.
    //   hold      : extra edges with start_i=1 after the result edge
    //   final_st  : start_i at the result edge (0 discards the result)
    //   chg       : operands/sign change randomly during the computation
    //   dropmid   : start_i randomly low during the computation (not at the result edge)
    //   annul_at  : edge index (1..33) sampling annul_i=1, 0 = none
    task automatic divide(input logic sg, input logic [31:0] a, input logic [31:0] b, input int hold,
                          input logic final_st, input bit chg, input bit dropmid, input int annul_at);
        int n;
        bit annulled;
        annulled = 0;
        n = (b == 32'h0) ? 2 : 34;
        @(posedge clk) begin start_i <= 1'b1; annul_i <= 1'b0; signed_div_i <= sg; opdata1_i <= a; opdata2_i <= b; end
        for (int k = 1; k < n && !annulled; k++) begin
            @(posedge clk);
            annul_i <= (k == annul_at);
            start_i <= (dropmid && ($urandom % 3 == 0)) ? 1'b0 : 1'b1;
            if (chg && ($urandom % 2)) begin
                opdata1_i <= ($urandom % 2) ? $urandom : 32'($urandom % 200);
                opdata2_i <= $urandom;
                signed_div_i <= $urandom % 2;
            end
            if (k == annul_at) begin
                @(posedge clk) begin annul_i <= 1'b0; start_i <= 1'b0; end
                annulled = 1;
            end
        end
        if (!annulled) @(posedge clk) begin start_i <= final_st; annul_i <= 1'b0; end      // result edge
        if (final_st && !annulled) begin
            for (int h = 0; h < hold; h++) @(posedge clk) begin
                start_i <= 1'b1;
                if ($urandom % 2) begin opdata1_i <= $urandom; opdata2_i <= $urandom; signed_div_i <= $urandom % 2; end
            end
            @(posedge clk) start_i <= 1'b0;                                  // ready_o/result_o clear
        end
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

    wire tb_match = (result_o_ref === (result_o_ref ^ result_o_dut ^ result_o_ref)) && (ready_o_ref === (ready_o_ref ^ ready_o_dut ^ ready_o_ref));

    always @(posedge clk, negedge clk) begin
        clocks++;
        if (!tb_match) begin
            if (errors == 0) errortime = $time;
            errors++;
        end
        if (!(result_o_ref === (result_o_ref ^ result_o_dut ^ result_o_ref))) begin
            if (errors_result_o == 0) errortime_result_o = $time;
            errors_result_o++;
        end
        if (!(ready_o_ref === (ready_o_ref ^ ready_o_dut ^ ready_o_ref))) begin
            if (errors_ready_o == 0) errortime_ready_o = $time;
            errors_ready_o++;
        end
    end

    initial begin
        rst <= 1'b1; signed_div_i <= 1'b0; opdata1_i <= 32'h0; opdata2_i <= 32'h0; start_i <= 1'b0; annul_i <= 1'b0;
        repeat (2) @(posedge clk);
        @(posedge clk) rst <= 1'b0;
        repeat (2) @(posedge clk);
        // unsigned
        divide(0, 32'd100, 32'd7, 3, 1, 0, 0, 0);
        divide(0, 32'hffffffff, 32'd1, 0, 1, 0, 0, 0);
        divide(0, 32'hffffffff, 32'hffffffff, 2, 1, 0, 0, 0);
        divide(0, 32'd5, 32'd10, 1, 1, 0, 0, 0);
        divide(0, 32'h80000000, 32'd3, 1, 1, 0, 0, 0);
        divide(0, 32'hf0000000, 32'hf0000001, 1, 1, 0, 0, 0);
        divide(0, 32'hdeadbeef, 32'h00012345, 1, 1, 0, 0, 0);
        // signed
        divide(1, -32'sd100, 32'd7, 1, 1, 0, 0, 0);
        divide(1, 32'd100, -32'sd7, 1, 1, 0, 0, 0);
        divide(1, -32'sd100, -32'sd7, 1, 1, 0, 0, 0);
        divide(1, 32'h80000000, 32'hffffffff, 1, 1, 0, 0, 0);
        divide(1, 32'h80000000, 32'd1, 1, 1, 0, 0, 0);
        divide(1, 32'd7, -32'sd100, 1, 1, 0, 0, 0);
        divide(1, -32'sd7, 32'd100, 1, 1, 0, 0, 0);
        divide(1, 32'hffffffff, 32'h80000000, 1, 1, 0, 0, 0);
        divide(1, 32'h7fffffff, 32'h80000000, 1, 1, 0, 0, 0);
        // divide by zero
        divide(0, 32'd1234, 32'd0, 2, 1, 0, 0, 0);
        divide(1, -32'sd1234, 32'd0, 0, 1, 0, 0, 0);
        divide(1, 32'd99, 32'd0, 0, 0, 0, 0, 0);
        // start_i low at the result edge: result discarded
        divide(0, 32'd1000, 32'd9, 0, 0, 0, 0, 0);
        divide(1, -32'sd1000, 32'd9, 0, 0, 0, 0, 0);
        // start_i dropping during the computation (ignored)
        divide(1, -32'sd123456, 32'd789, 1, 1, 0, 1, 0);
        // annul during the computation
        divide(0, 32'd1000, 32'd9, 0, 1, 0, 0, 1);
        divide(0, 32'd1000, 32'd9, 0, 1, 0, 0, 17);
        divide(1, -32'sd1000, 32'd9, 0, 1, 0, 0, 33);
        // operands changing during the computation (signs taken at the edge before ready_o)
        divide(1, -32'sd5000, 32'd77, 1, 1, 1, 0, 0);
        divide(0, 32'hfffffff0, 32'h90000000, 1, 1, 1, 0, 0);
        // unsigned magnitudes at the start edge (remainder >= 2^31), signed with a positive opdata1_i at the
        // sign-fix edge: neither quotient nor remainder is negated
        @(posedge clk) begin start_i <= 1'b1; signed_div_i <= 1'b0; opdata1_i <= 32'hf0000000; opdata2_i <= 32'hf0000001; end
        repeat (32) @(posedge clk);
        @(posedge clk) begin signed_div_i <= 1'b1; opdata1_i <= 32'h00000005; opdata2_i <= 32'h00000003; end
        @(posedge clk) start_i <= 1'b1;
        @(posedge clk) start_i <= 1'b1;
        @(posedge clk) start_i <= 1'b0;
        @(posedge clk) start_i <= 1'b0;
        // random traffic
        repeat (150) begin
            logic [31:0] a, b;
            int kind;
            kind = $urandom % 8;
            a = (kind == 0) ? 32'($urandom % 300) : $urandom;
            b = (kind == 1) ? 32'h0 : (kind == 2) ? 32'($urandom % 16) : (kind == 3) ? -32'sd1 : $urandom;
            repeat ($urandom % 3) @(posedge clk) begin start_i <= 1'b0; opdata1_i <= $urandom; opdata2_i <= $urandom; end
            divide($urandom % 2, a, b, $urandom % 4, ($urandom % 6) != 0, ($urandom % 3) == 0, ($urandom % 3) == 0,
                   (($urandom % 6) == 0) ? 1 + ($urandom % 33) : 0);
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

    initial begin
        #1000000
        $display("TIMEOUT");
        $finish();
    end

endmodule
