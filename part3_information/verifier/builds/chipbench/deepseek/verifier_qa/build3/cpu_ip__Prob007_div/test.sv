`timescale 1ns/1ps

module tb;
    reg clk = 0;
    always #5 clk = ~clk;

    reg rst, signed_div_i, start_i, annul_i;
    reg [31:0] opdata1_i, opdata2_i;
    wire [63:0] result_o_ref, result_o_dut;
    wire ready_o_ref, ready_o_dut;
    integer errors = 0, samples = 0, i;

    RefModule r(.clk(clk), .rst(rst), .signed_div_i(signed_div_i), .opdata1_i(opdata1_i),
        .opdata2_i(opdata2_i), .start_i(start_i), .annul_i(annul_i),
        .result_o(result_o_ref), .ready_o(ready_o_ref));
    TopModule d(.clk(clk), .rst(rst), .signed_div_i(signed_div_i), .opdata1_i(opdata1_i),
        .opdata2_i(opdata2_i), .start_i(start_i), .annul_i(annul_i),
        .result_o(result_o_dut), .ready_o(ready_o_dut));

    task automatic check;
        begin
            samples = samples + 1;
            if (result_o_ref !== result_o_dut) errors = errors + 1;
            if (ready_o_ref !== ready_o_dut) errors = errors + 1;
        end
    endtask

    always @(posedge clk) begin
        #1;
        check;
    end

    task automatic run_until_idle;
        begin
            repeat (40) @(posedge clk);
        end
    endtask

    initial begin
        rst = 1; signed_div_i = 0; start_i = 0; annul_i = 0; opdata1_i = 0; opdata2_i = 0;
        repeat (2) @(posedge clk);
        @(negedge clk) rst = 0;

        @(negedge clk);
        signed_div_i = 0; opdata1_i = 32'd1000; opdata2_i = 32'd7; start_i = 1;
        run_until_idle;
        @(negedge clk) start_i = 0;
        repeat (3) @(posedge clk);

        @(negedge clk);
        signed_div_i = 1; opdata1_i = -32'sd1000; opdata2_i = 32'sd7; start_i = 1;
        repeat (40) @(posedge clk);
        @(negedge clk) start_i = 0;
        repeat (3) @(posedge clk);

        @(negedge clk);
        signed_div_i = 1; opdata1_i = -32'sd1000; opdata2_i = -32'sd7; start_i = 1;
        repeat (40) @(posedge clk);
        @(negedge clk) start_i = 0;
        repeat (3) @(posedge clk);

        @(negedge clk);
        signed_div_i = 0; opdata1_i = 32'd1234; opdata2_i = 32'd0; start_i = 1;
        repeat (5) @(posedge clk);
        @(negedge clk) start_i = 0;
        repeat (3) @(posedge clk);

        @(negedge clk);
        signed_div_i = 0; opdata1_i = 32'd55; opdata2_i = 32'd9; start_i = 1;
        repeat (5) @(posedge clk);
        @(negedge clk) start_i = 0;
        repeat (40) @(posedge clk);

        @(negedge clk);
        signed_div_i = 1; opdata1_i = 32'd55; opdata2_i = 32'd9; start_i = 1;
        repeat (10) @(posedge clk);
        @(negedge clk) annul_i = 1;
        @(posedge clk); #1 check;
        @(negedge clk) begin annul_i = 0; start_i = 0; end
        repeat (40) @(posedge clk);

        for (i = 0; i < 250; i = i + 1) begin
            @(negedge clk);
            signed_div_i = $urandom;
            opdata1_i = $urandom;
            opdata2_i = ($urandom % 17 == 0) ? 32'd0 : $urandom;
            start_i = ($urandom % 23) != 0;
            annul_i = 1'b0;
        end
        @(negedge clk) begin start_i = 0; annul_i = 0; end
        repeat (40) @(posedge clk);
        $finish;
    end

    final begin
        $display("Mismatches: %0d in %0d samples", errors, samples);
    end
endmodule
