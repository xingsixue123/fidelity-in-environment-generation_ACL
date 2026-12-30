`timescale 1ps/1ps

module tb;

    reg clk = 1'b0;
    always #5 clk = ~clk;

    logic rst;
    logic data;
    wire  flag_ref, flag_dut;

    RefModule good1 (
        .clk  (clk),
        .rst  (rst),
        .data (data),
        .flag (flag_ref)
    );

    TopModule top_module1 (
        .clk  (clk),
        .rst  (rst),
        .data (data),
        .flag (flag_dut)
    );

    int errors = 0;
    int samples = 0;
    bit check_en = 1'b0;

    wire tb_match = (flag_ref === (flag_ref ^ flag_dut ^ flag_ref));

    always @(posedge clk or negedge clk) begin
        #1;
        if (check_en) begin
            samples++;
            if (!tb_match) begin
                if (errors < 10)
                    $display("Mismatch at time %0t: rst=%b data=%b | ref=%b dut=%b",
                             $time, rst, data, flag_ref, flag_dut);
                errors++;
            end
        end
    end

    integer i, seed;

    initial begin
        rst  <= 1'b0;
        data <= 1'b0;

        @(posedge clk);
        check_en <= 1'b1;
        @(posedge clk);
        rst <= 1'b1;

        // Test all 10 state-input transitions:
        // S0(0)->S0, S0(1)->S1, S1(0)->S1, S1(1)->S2, S2(0)->S2, S2(1)->S3, S3(0)->S3, S3(1)->S4
        data <= 1'b0; @(posedge clk);
        data <= 1'b1; @(posedge clk); // -> S1
        data <= 1'b0; @(posedge clk); // stay S1
        data <= 1'b0; @(posedge clk); // stay S1
        data <= 1'b1; @(posedge clk); // -> S2
        data <= 1'b0; @(posedge clk); // stay S2
        data <= 1'b1; @(posedge clk); // -> S3
        data <= 1'b0; @(posedge clk); // stay S3
        data <= 1'b1; @(posedge clk); // -> S4 (flag=1)

        // S4(1)->S1, then 3 more 1s -> S4 (proves S4(1)->S1, not S0)
        data <= 1'b1; @(posedge clk); // S4 -> S1 (flag=0)
        data <= 1'b1; @(posedge clk); // -> S2
        data <= 1'b1; @(posedge clk); // -> S3
        data <= 1'b1; @(posedge clk); // -> S4 (flag=1)

        // S4(0)->S0, then 4 1s -> S4 (proves S4(0)->S0, not S1)
        data <= 1'b0; @(posedge clk); // S4 -> S0 (flag=0)
        data <= 1'b1; @(posedge clk); // -> S1
        data <= 1'b1; @(posedge clk); // -> S2
        data <= 1'b1; @(posedge clk); // -> S3 (flag=0)
        data <= 1'b1; @(posedge clk); // -> S4 (flag=1)

        // Async reset at negedge clk while in S4 (flag must drop immediately!)
        @(negedge clk);
        rst <= 1'b0;
        @(posedge clk);
        rst <= 1'b1;

        // Continuous data=1 stream (16 cycles -> S4 at cycles 4, 8, 12, 16)
        data <= 1'b1;
        repeat (16) @(posedge clk);

        // Reach S3 then async reset at negedge clk
        data <= 1'b1;
        repeat (3) @(posedge clk); // S4->S1->S2->S3
        @(negedge clk);
        rst <= 1'b0;
        @(posedge clk);
        rst <= 1'b1;

        // Verify reset went to S0 (needs 4 ones, not 1)
        data <= 1'b1;
        repeat (5) @(posedge clk);

        // Randomized stress with occasional async resets
        seed = 32'h2020_CAFE;
        for (i = 0; i < 250; i = i + 1) begin
            @(posedge clk);
            data <= $random(seed);
            if ((({$random(seed)} % 37) == 0)) begin
                @(negedge clk);
                rst <= 1'b0;
                @(posedge clk);
                rst <= 1'b1;
            end
        end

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
