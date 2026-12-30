`timescale 1ps/1ps

module tb;

    reg clk_fast = 1'b0;
    always #5 clk_fast = ~clk_fast;

    reg clk_slow = 1'b0;
    initial begin
        #2;
        forever #50 clk_slow = ~clk_slow;
    end

    logic rst_n;
    logic data_in;
    wire  data_out_ref, data_out_dut;

    RefModule good1 (
        .clk_fast (clk_fast),
        .clk_slow (clk_slow),
        .rst_n    (rst_n),
        .data_in  (data_in),
        .data_out (data_out_ref)
    );

    TopModule top_module1 (
        .clk_fast (clk_fast),
        .clk_slow (clk_slow),
        .rst_n    (rst_n),
        .data_in  (data_in),
        .data_out (data_out_dut)
    );

    int errors = 0;
    int samples = 0;
    bit check_en = 1'b0;

    wire tb_match = (data_out_ref === (data_out_ref ^ data_out_dut ^ data_out_ref));

    always @(posedge clk_fast or negedge clk_fast) begin
        #1;
        if (check_en) begin
            samples++;
            if (!tb_match) begin
                if (errors < 10)
                    $display("Mismatch (fast) at time %0t: rst_n=%b data_in=%b | ref=%b dut=%b",
                             $time, rst_n, data_in, data_out_ref, data_out_dut);
                errors++;
            end
        end
    end

    always @(posedge clk_slow) begin
        #1;
        if (check_en) begin
            samples++;
            if (!tb_match) begin
                if (errors < 10)
                    $display("Mismatch (slow) at time %0t: rst_n=%b data_in=%b | ref=%b dut=%b",
                             $time, rst_n, data_in, data_out_ref, data_out_dut);
                errors++;
            end
        end
    end

    integer phase;

    initial begin
        rst_n   = 1'b0;
        data_in = 1'b0;

        @(posedge clk_slow);
        check_en = 1'b1;
        @(posedge clk_slow);
        @(posedge clk_fast);
        rst_n <= 1'b1;

        repeat (2) @(posedge clk_slow);

        // Test single-clk_fast-cycle pulses at all 10 phases relative to clk_slow,
        // spaced >= 6 clk_slow cycles apart
        for (phase = 0; phase < 10; phase = phase + 1) begin
            @(posedge clk_slow);
            repeat (phase) @(posedge clk_fast);
            @(posedge clk_fast);
            data_in <= 1'b1;
            @(posedge clk_fast);
            data_in <= 1'b0;
            repeat (6) @(posedge clk_slow);
        end

        // Test async rst_n=0 while data_out == 1 (after 2nd posedge clk_slow)
        @(posedge clk_slow);
        repeat (3) @(posedge clk_fast);
        data_in <= 1'b1;
        @(posedge clk_fast);
        data_in <= 1'b0;
        @(posedge clk_slow);
        @(posedge clk_slow);
        // data_out is now 1; assert async reset before 3rd posedge clk_slow
        @(negedge clk_fast);
        rst_n <= 1'b0;
        @(posedge clk_slow);
        @(posedge clk_fast);
        rst_n <= 1'b1;
        repeat (4) @(posedge clk_slow);

        // Test async rst_n=0 while toggle is in flight (between 1st and 2nd clk_slow)
        @(posedge clk_slow);
        repeat (4) @(posedge clk_fast);
        data_in <= 1'b1;
        @(posedge clk_fast);
        data_in <= 1'b0;
        @(posedge clk_slow);
        @(negedge clk_fast);
        rst_n <= 1'b0;
        @(posedge clk_slow);
        @(posedge clk_fast);
        rst_n <= 1'b1;
        repeat (4) @(posedge clk_slow);

        // Post-reset normal pulses
        for (phase = 0; phase < 3; phase = phase + 1) begin
            @(posedge clk_slow);
            repeat (phase * 3) @(posedge clk_fast);
            @(posedge clk_fast);
            data_in <= 1'b1;
            @(posedge clk_fast);
            data_in <= 1'b0;
            repeat (6) @(posedge clk_slow);
        end

        @(posedge clk_slow);
        #2 $finish;
    end

    final begin
        $display("Mismatches: %0d in %0d samples", errors, samples);
    end

    initial begin
        #1000000;
        $display("TIMEOUT");
        $finish;
    end

endmodule
