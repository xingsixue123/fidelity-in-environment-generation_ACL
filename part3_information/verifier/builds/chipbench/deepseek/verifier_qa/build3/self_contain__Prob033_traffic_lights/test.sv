`timescale 1ns/1ps

module tb;
    reg clk = 0;
    always #5 clk = ~clk;

    reg rst_n, pass_request;
    wire [7:0] clock_ref, clock_dut;
    wire red_ref, yellow_ref, green_ref, red_dut, yellow_dut, green_dut;
    integer errors = 0, samples = 0, i;

    RefModule r(.clk(clk), .rst_n(rst_n), .pass_request(pass_request),
        .clock(clock_ref), .red(red_ref), .yellow(yellow_ref), .green(green_ref));
    TopModule d(.clk(clk), .rst_n(rst_n), .pass_request(pass_request),
        .clock(clock_dut), .red(red_dut), .yellow(yellow_dut), .green(green_dut));

    task automatic check;
        begin
            samples = samples + 1;
            if (clock_ref !== clock_dut) errors = errors + 1;
            if (red_ref !== red_dut) errors = errors + 1;
            if (yellow_ref !== yellow_dut) errors = errors + 1;
            if (green_ref !== green_dut) errors = errors + 1;
        end
    endtask

    always @(posedge clk) begin
        #1;
        check;
    end

    initial begin
        rst_n = 1'b0; pass_request = 1'b0;
        #1 check;
        @(negedge clk) rst_n = 1'b1;
        repeat (10) @(negedge clk);
        repeat (15) @(negedge clk) pass_request = 1'b1;
        @(negedge clk) pass_request = 1'b0;
        repeat (120) @(negedge clk);
        for (i = 0; i < 1200; i = i + 1) begin
            @(negedge clk) pass_request = (($urandom % 17) == 0);
        end
        @(negedge clk) rst_n = 1'b0;
        #1 check;
        @(negedge clk) begin rst_n = 1'b1; pass_request = 1'b0; end
        repeat (100) @(negedge clk);
        @(negedge clk);
        $finish;
    end

    final begin
        $display("Mismatches: %0d in %0d samples", errors, samples);
    end
endmodule
