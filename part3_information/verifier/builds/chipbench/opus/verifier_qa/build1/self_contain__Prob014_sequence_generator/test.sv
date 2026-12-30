`timescale 1 ps/1 ps

module tb();

    int errors = 0;
    int errortime = 0;
    int clocks = 0;
    int errors_data = 0;
    int errortime_data = 0;

    reg clk = 0;
    initial forever #5 clk = ~clk;

    logic rst_n;
    logic data_ref;
    logic data_dut;

    RefModule good1 (
        .clk(clk),
        .rst_n(rst_n),
        .data(data_ref) );

    TopModule top_module1 (
        .clk(clk),
        .rst_n(rst_n),
        .data(data_dut) );

    wire tb_match = (data_ref === (data_ref ^ data_dut ^ data_ref));

    always @(posedge clk, negedge clk) begin
        clocks++;
        if (!tb_match) begin
            if (errors == 0) errortime = $time;
            errors++;
        end
        if (!(data_ref === (data_ref ^ data_dut ^ data_ref))) begin
            if (errors_data == 0) errortime_data = $time;
            errors_data++;
        end
    end

    initial begin
        rst_n <= 1'b0;
        repeat (2) @(posedge clk);
        #2 rst_n = 1'b1;
        repeat (40) @(posedge clk);
        for (int i = 0; i < 12; i++) begin
            #3 rst_n = 1'b0;
            repeat (1 + i % 3) @(posedge clk);
            #3 rst_n = 1'b1;
            repeat (7 + 3 * i) @(posedge clk);
        end
        repeat (30) @(posedge clk);
        #1 $finish;
    end

    final begin
        if (errors_data) $display("Hint: Output '%s' has %0d mismatches. First mismatch occurred at time %0d.", "data", errors_data, errortime_data);
        else $display("Hint: Output '%s' has no mismatches.", "data");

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
