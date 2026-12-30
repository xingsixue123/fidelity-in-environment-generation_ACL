`timescale 1 ps/1 ps

module tb();
    logic clk = 0;
    logic rst_n, data, data_valid;
    logic match_ref, match_dut;

    always #5 clk = ~clk;

    RefModule good1 (
        .clk        (clk),
        .rst_n      (rst_n),
        .data       (data),
        .data_valid (data_valid),
        .match      (match_ref)
    );

    TopModule top_module1 (
        .clk        (clk),
        .rst_n      (rst_n),
        .data       (data),
        .data_valid (data_valid),
        .match      (match_dut)
    );

    wire tb_match = (match_ref === (match_ref ^ match_dut ^ match_ref));

    int errors = 0;
    int samples = 0;
    bit check_en = 0;

    always @(posedge clk, negedge clk) begin
        #4;
        if (check_en) begin
            samples++;
            if (!tb_match) begin
                if (errors < 10)
                    $display("Mismatch at time %0t: rst_n=%b vld=%b data=%b ref=%b dut=%b",
                             $time, rst_n, data_valid, data, match_ref, match_dut);
                errors++;
            end
        end
    end

    task automatic step(input logic vld, input logic d);
        begin
            data_valid <= vld;
            data       <= d;
            @(posedge clk);
        end
    endtask

    initial begin
        int k;
        rst_n      = 1'b1;
        data       = 1'b0;
        data_valid = 1'b0;
        #1;
        rst_n = 1'b0;

        // Hold reset across 2 rising edges (accepts both async and sync reset)
        repeat (2) @(posedge clk);
        check_en <= 1'b1;
        rst_n    <= 1'b1;

        // Basic 0110 with data_valid=0 in accept cycle (must pulse 1 cycle then restart)
        step(1, 0); step(1, 1); step(1, 1); step(1, 0);
        step(0, 1); step(0, 1); step(0, 0); // invalid cycles after match

        // Test non-overlapping: 0110110 -> ONLY 1 match!
        step(1, 0); step(1, 1); step(1, 1); step(1, 0);
        step(1, 1); step(1, 1); step(1, 0);

        // Test back-to-back non-overlapping: 0110_0110 -> 2 matches!
        step(1, 0); step(1, 1); step(1, 1); step(1, 0);
        step(1, 0); step(1, 1); step(1, 1); step(1, 0);
        step(0, 0);

        // Test invalid bubbles interleaved in middle of 0110 (must hold partial state!)
        step(1, 0); step(0, 0); step(0, 1);
        step(1, 1); step(0, 0);
        step(1, 1); step(0, 1); step(0, 1);
        step(1, 0); step(0, 0);

        // Test partial prefix recovery: 00110, 010110, 01110110
        step(1, 0); step(1, 0); step(1, 1); step(1, 1); step(1, 0); step(0, 0);
        step(1, 0); step(1, 1); step(1, 0); step(1, 1); step(1, 1); step(1, 0); step(0, 0);
        step(1, 0); step(1, 1); step(1, 1); step(1, 1); step(1, 0); step(1, 1); step(1, 1); step(1, 0); step(0, 0);

        // Mid-run reset from S3 (match==0 so both sync and async reset agree cleanly!)
        step(1, 0); step(1, 1); step(1, 1);
        rst_n <= 1'b0;
        repeat (2) @(posedge clk);
        rst_n <= 1'b1;
        // Feed 0 right after reset: must NOT match!
        step(1, 0); step(1, 1); step(1, 1); step(1, 0); step(0, 0);

        // Randomized stress
        for (k = 0; k < 250; k++) begin
            step($urandom_range(0, 2) != 0, $urandom_range(0, 1));
        end
        step(0, 0);
        #4;
        $finish;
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
