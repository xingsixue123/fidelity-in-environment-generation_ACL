`timescale 1ns/1ps

module tb;
    reg clk = 0;
    always #5 clk = ~clk;

    reg rst, d1, d2, sel;
    wire out1_ref, out2_ref, out3_ref, out1_dut, out2_dut, out3_dut;
    integer errors = 0, samples = 0, i;

    RefModule r(.clk(clk), .rst(rst), .d1(d1), .d2(d2), .sel(sel),
        .out1(out1_ref), .out2(out2_ref), .out3(out3_ref));
    TopModule d(.clk(clk), .rst(rst), .d1(d1), .d2(d2), .sel(sel),
        .out1(out1_dut), .out2(out2_dut), .out3(out3_dut));

    task automatic check;
        begin
            samples = samples + 1;
            if (out1_ref !== out1_dut) errors = errors + 1;
            if (out2_ref !== out2_dut) errors = errors + 1;
            if (out3_ref !== out3_dut) errors = errors + 1;
        end
    endtask

    always @(posedge clk) begin
        #1;
        check;
    end

    initial begin
        rst = 1'b0; d1 = 1'b0; d2 = 1'b0; sel = 1'b0;
        #1 check;
        @(negedge clk) rst = 1'b1;
        @(negedge clk) begin d2 = 1'b1; sel = 1'b0; end
        repeat (8) @(negedge clk);
        @(negedge clk) d2 = 1'b0;
        repeat (3) @(negedge clk);
        @(negedge clk) begin d2 = 1'b1; sel = 1'b1; end
        repeat (13) @(negedge clk);
        @(negedge clk) d2 = 1'b0;
        repeat (3) @(negedge clk);
        @(negedge clk) begin d1 = 1'b1; d2 = 1'b1; sel = 1'b0; end
        repeat (5) @(negedge clk);
        @(negedge clk) begin d1 = 1'b0; d2 = 1'b0; end
        for (i = 0; i < 1200; i = i + 1) begin
            @(negedge clk);
            d1 = $urandom;
            d2 = $urandom;
            sel = $urandom;
        end
        @(negedge clk) rst = 1'b0;
        #1 check;
        @(negedge clk) begin rst = 1'b1; d1 = 0; d2 = 0; sel = 0; end
        repeat (30) begin
            @(negedge clk);
            d1 = $urandom;
            d2 = $urandom;
            sel = $urandom;
        end
        @(negedge clk);
        $finish;
    end

    final begin
        $display("Mismatches: %0d in %0d samples", errors, samples);
    end
endmodule
