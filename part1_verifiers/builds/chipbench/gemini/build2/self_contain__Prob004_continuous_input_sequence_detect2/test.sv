`timescale 1 ps/1 ps

module tb();

    typedef struct packed {
        int errors;
        int errortime;
        int clocks;
    } stats;

    stats stats1;

    reg clk = 0;
    initial forever #5 clk = ~clk;

    logic rst_n, data, data_valid;
    wire  match_ref, match_dut;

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

    task automatic drive_bit(input logic d, input logic v);
        begin
            @(posedge clk);
            data       <= d;
            data_valid <= v;
        end
    endtask

    integer seed;

    initial begin
        seed = 32'h0404_DDDD;
        rst_n = 1'b0; data = 1'b0; data_valid = 1'b0;

        repeat (2) @(posedge clk);
        rst_n <= 1'b1;

        // 1. Clean 0110 with data_valid=1, followed by data_valid=0 during accept cycle
        drive_bit(0, 1); drive_bit(1, 1); drive_bit(1, 1); drive_bit(0, 1);
        drive_bit(0, 0); // accept cycle has data_valid=0 -> match=1 for 1 cycle, restarts at S0!
        drive_bit(1, 1); drive_bit(1, 1); drive_bit(0, 1); // must NOT match (restarted at S0, no saved 0!)

        // 2. Back-to-back non-overlapping 0110_0110 (must detect TWICE!)
        drive_bit(0, 1); drive_bit(1, 1); drive_bit(1, 1); drive_bit(0, 1);
        drive_bit(0, 1); drive_bit(1, 1); drive_bit(1, 1); drive_bit(0, 1);
        drive_bit(1, 0);

        // 3. Overlapping 0110_110 (must detect ONLY ONCE!)
        drive_bit(0, 1); drive_bit(1, 1); drive_bit(1, 1); drive_bit(0, 1);
        drive_bit(1, 1); drive_bit(1, 1); drive_bit(0, 1);
        drive_bit(0, 0);

        // 4. 0110 with invalid cycles inserted between every valid bit
        drive_bit(0, 1); drive_bit(0, 0); drive_bit(1, 0);
        drive_bit(1, 1); drive_bit(0, 0);
        drive_bit(1, 1); drive_bit(1, 0); drive_bit(0, 0);
        drive_bit(0, 1);
        drive_bit(1, 0); // accept cycle with data_valid=0

        // 5. Prefix retries: 00110, 010110, 01110110
        drive_bit(0, 1); drive_bit(0, 1); drive_bit(1, 1); drive_bit(1, 1); drive_bit(0, 1);
        drive_bit(1, 0);
        drive_bit(0, 1); drive_bit(1, 1); drive_bit(0, 1); drive_bit(1, 1); drive_bit(1, 1); drive_bit(0, 1);
        drive_bit(1, 0);
        drive_bit(0, 1); drive_bit(1, 1); drive_bit(1, 1); drive_bit(1, 1);
        drive_bit(0, 1); drive_bit(1, 1); drive_bit(1, 1); drive_bit(0, 1);
        drive_bit(0, 0);

        // 6. Mid-run reset (synchronous-safe, works for sync or async reset)
        drive_bit(0, 1); drive_bit(1, 1); drive_bit(1, 1);
        @(negedge clk); #3;
        rst_n = 1'b0;
        @(posedge clk); data <= 1'b0; data_valid <= 1'b1;
        @(posedge clk); rst_n <= 1'b1;
        drive_bit(0, 1); // must NOT match because previous 011 was reset

        // 7. Randomized stress
        repeat (400) begin
            drive_bit($random(seed), (($unsigned($random(seed)) % 3) != 0));
        end

        @(negedge clk);
        #2 $finish;
    end

    always @(posedge clk, negedge clk) begin
        #1;
        stats1.clocks++;
        if (!tb_match) begin
            if (stats1.errors == 0) stats1.errortime = $time;
            stats1.errors++;
        end
    end

    final begin
        $display("Simulation finished at %0d ps", $time);
        $display("Mismatches: %0d in %0d samples", stats1.errors, stats1.clocks);
    end

    initial begin
        #1000000
        $display("TIMEOUT");
        $finish();
    end

endmodule
