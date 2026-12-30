`timescale 1ps/1ps

module tb;

    reg clk_in = 1'b0;
    always #5 clk_in = ~clk_in;

    logic rst;
    wire  clk_out7_ref, clk_out7_dut;

    RefModule good1 (
        .clk_in   (clk_in),
        .rst      (rst),
        .clk_out7 (clk_out7_ref)
    );

    TopModule top_module1 (
        .clk_in   (clk_in),
        .rst      (rst),
        .clk_out7 (clk_out7_dut)
    );

    int errors = 0;
    int samples = 0;
    bit check_en = 1'b0;

    wire tb_match = (clk_out7_ref === (clk_out7_ref ^ clk_out7_dut ^ clk_out7_ref));

    always @(posedge clk_in or negedge clk_in) begin
        #1;
        if (check_en) begin
            samples++;
            if (!tb_match) begin
                if (errors < 10)
                    $display("Mismatch at time %0t: rst=%b clk_in=%b | ref=%b dut=%b",
                             $time, rst, clk_in, clk_out7_ref, clk_out7_dut);
                errors++;
            end
        end
    end

    task automatic apply_reset;
        begin
            // Mask checks across assertion so both sync and async reset settle identically
            check_en = 1'b0;
            rst <= 1'b0;
            @(posedge clk_in);
            @(negedge clk_in);
            // Both posedge and negedge have occurred with rst==0; enable checking during reset
            check_en = 1'b1;
            @(posedge clk_in);
            @(negedge clk_in);
            // Deassert cleanly after negedge so next active edge is posedge clk_in
            #2;
            rst = 1'b1;
        end
    endtask

    initial begin
        rst = 1'b0;
        check_en = 1'b0;

        // Initial reset across full clock cycle (both posedge and negedge)
        @(posedge clk_in);
        @(negedge clk_in);
        check_en = 1'b1;
        @(posedge clk_in);
        @(negedge clk_in);
        #2;
        rst = 1'b1;

        // Run 12 full output periods (84 input cycles)
        repeat (84) @(posedge clk_in);

        // Mid-run reset during high phase (cnt==4/5)
        repeat (5) @(posedge clk_in);
        apply_reset();

        // Run 5 more full output periods (35 input cycles)
        repeat (35) @(posedge clk_in);

        // Mid-run reset starting on negedge during low phase
        repeat (2) @(posedge clk_in);
        @(negedge clk_in);
        apply_reset();

        // Run 4 more full output periods (28 input cycles)
        repeat (28) @(posedge clk_in);

        @(negedge clk_in);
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
