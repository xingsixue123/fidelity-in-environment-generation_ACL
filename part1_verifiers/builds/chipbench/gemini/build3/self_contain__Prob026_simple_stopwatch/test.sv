`timescale 1ps/1ps

module tb;

    reg clk = 1'b0;
    always #5 clk = ~clk;

    logic       rst_n;
    wire  [5:0] second_ref, second_dut;
    wire  [5:0] minute_ref, minute_dut;

    RefModule good1 (
        .clk    (clk),
        .rst_n  (rst_n),
        .second (second_ref),
        .minute (minute_ref)
    );

    TopModule top_module1 (
        .clk    (clk),
        .rst_n  (rst_n),
        .second (second_dut),
        .minute (minute_dut)
    );

    int errors = 0;
    int samples = 0;
    bit check_en = 1'b0;

    wire [11:0] ref_vec = {minute_ref, second_ref};
    wire [11:0] dut_vec = {minute_dut, second_dut};
    wire tb_match = (ref_vec === (ref_vec ^ dut_vec ^ ref_vec));

    always @(posedge clk or negedge clk) begin
        #1;
        if (check_en) begin
            samples++;
            if (!tb_match) begin
                if (errors < 10)
                    $display("Mismatch at time %0t: rst_n=%b | ref=(%0d:%0d) dut=(%0d:%0d)",
                             $time, rst_n, minute_ref, second_ref, minute_dut, second_dut);
                errors++;
            end
        end
    end

    initial begin
        rst_n <= 1'b0;

        @(posedge clk);
        check_en <= 1'b1;
        @(posedge clk);
        rst_n <= 1'b1;

        // Run past 60 minutes (3601 cycles to reach minute=60, second=1, plus >120 paused cycles)
        repeat (3730) @(posedge clk);

        // Async reset at negedge clk while paused at (minute=60, second=1)
        @(negedge clk);
        rst_n <= 1'b0;
        @(posedge clk);
        rst_n <= 1'b1;

        // Verify clean restart across multiple minute rollovers
        repeat (135) @(posedge clk);

        // Mid-count async reset at negedge clk while both minute and second are non-zero
        @(negedge clk);
        rst_n <= 1'b0;
        @(posedge clk);
        rst_n <= 1'b1;

        // Count past first minute rollover again
        repeat (75) @(posedge clk);

        @(posedge clk);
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
