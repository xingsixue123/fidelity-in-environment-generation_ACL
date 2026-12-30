`timescale 1ns/1ps

module tb;
    reg clk = 0;
    always #5 clk = ~clk;

    reg rst_n, set, boost;
    reg [9:0] money;
    wire [9:0] remain_ref, remain_dut;
    wire yellow_ref, red_ref, yellow_dut, red_dut;
    integer errors = 0, samples = 0, i;

    RefModule r(.clk(clk), .rst_n(rst_n), .money(money), .set(set), .boost(boost),
        .remain(remain_ref), .yellow(yellow_ref), .red(red_ref));
    TopModule d(.clk(clk), .rst_n(rst_n), .money(money), .set(set), .boost(boost),
        .remain(remain_dut), .yellow(yellow_dut), .red(red_dut));

    task automatic check;
        begin
            samples = samples + 1;
            if (remain_ref !== remain_dut) errors = errors + 1;
            if (yellow_ref !== yellow_dut) errors = errors + 1;
            if (red_ref !== red_dut) errors = errors + 1;
        end
    endtask

    always @(posedge clk) begin
        #1;
        check;
    end

    initial begin
        rst_n = 1'b0; set = 1'b0; boost = 1'b0; money = 10'd0;
        #1 check;
        @(negedge clk) rst_n = 1'b1;
        repeat (20) @(negedge clk);
        @(negedge clk) begin set = 1'b1; money = 10'd1023; end
        repeat (3) @(negedge clk);
        @(negedge clk) set = 1'b0;
        for (i = 0; i < 60; i = i + 1) begin
            @(negedge clk) boost = ~boost;
        end
        for (i = 0; i < 2000; i = i + 1) begin
            @(negedge clk);
            set = (($urandom % 5) == 0);
            money = $urandom;
            boost = $urandom;
        end
        @(negedge clk) begin set = 1'b0; rst_n = 1'b0; end
        #1 check;
        @(negedge clk) begin rst_n = 1'b1; set = 1'b0; boost = 1'b0; money = 10'd0; end
        repeat (40) begin
            @(negedge clk);
            set = $urandom;
            money = $urandom;
            boost = $urandom;
        end
        @(negedge clk);
        $finish;
    end

    final begin
        $display("Mismatches: %0d in %0d samples", errors, samples);
    end
endmodule
