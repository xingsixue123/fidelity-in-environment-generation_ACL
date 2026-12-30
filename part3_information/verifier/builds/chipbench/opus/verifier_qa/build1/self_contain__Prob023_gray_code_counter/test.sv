`timescale 1 ps/1 ps

module tb();

    int errors = 0;
    int errortime = 0;
    int clocks = 0;
    int errors_gray_out = 0;
    int errortime_gray_out = 0;

    reg clk = 0;
    initial forever #5 clk = ~clk;

    logic rst_n;
    logic [3:0] gray_out_ref;
    logic [3:0] gray_out_dut;

    RefModule good1 (
        .clk(clk),
        .rst_n(rst_n),
        .gray_out(gray_out_ref) );

    TopModule top_module1 (
        .clk(clk),
        .rst_n(rst_n),
        .gray_out(gray_out_dut) );

    wire tb_match = (gray_out_ref === (gray_out_ref ^ gray_out_dut ^ gray_out_ref));

    always @(posedge clk, negedge clk) begin
        clocks++;
        if (!tb_match) begin
            if (errors == 0) errortime = $time;
            errors++;
        end
        if (!(gray_out_ref === (gray_out_ref ^ gray_out_dut ^ gray_out_ref))) begin
            if (errors_gray_out == 0) errortime_gray_out = $time;
            errors_gray_out++;
        end
    end

    initial begin
        rst_n <= 1'b0;
        repeat (2) @(posedge clk);
        #2 rst_n = 1'b1;
        repeat (80) @(posedge clk);
        for (int i = 0; i < 6; i++) begin
            #3 rst_n = 1'b0;
            repeat (1 + i % 2) @(posedge clk);
            #3 rst_n = 1'b1;
            repeat (5 + 7 * i) @(posedge clk);
        end
        repeat (40) @(posedge clk);
        #1 $finish;
    end

    final begin
        if (errors_gray_out) $display("Hint: Output '%s' has %0d mismatches. First mismatch occurred at time %0d.", "gray_out", errors_gray_out, errortime_gray_out);
        else $display("Hint: Output '%s' has no mismatches.", "gray_out");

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
