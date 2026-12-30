`timescale 1 ps/1 ps

module tb();

    typedef struct packed {
        int errors;
        int errortime;
        int clocks;
    } stats;

    stats stats1;

    // 10:1 frequency ratio, non-colliding edges (clk_fast edges at 0 mod 5, clk_slow edges at 2 mod 5)
    reg clk_fast = 0;
    initial forever #5 clk_fast = ~clk_fast;

    reg clk_slow = 0;
    initial begin
        #2;
        forever #50 clk_slow = ~clk_slow;
    end

    logic rst_n, data_in;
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

    wire tb_match = (data_out_ref === (data_out_ref ^ data_out_dut ^ data_out_ref));

    task automatic send_fast_pulse(input int offset_fast_cycles);
        begin
            @(posedge clk_slow);
            repeat (offset_fast_cycles) @(posedge clk_fast);
            data_in <= 1'b1;
            @(posedge clk_fast);
            data_in <= 1'b0;
            repeat (6) @(posedge clk_slow);
        end
    endtask

    integer p;

    initial begin
        rst_n = 1'b0; data_in = 1'b0;

        repeat (2) @(posedge clk_slow);
        @(posedge clk_fast);
        rst_n <= 1'b1;
        repeat (2) @(posedge clk_slow);

        // Send 10 well-separated single-cycle fast pulses at every phase offset (0..9) within a slow cycle
        // Tests both 0->1 and 1->0 toggles of toggle_fast, and exact 2nd-to-3rd clk_slow edge alignment
        for (p = 0; p < 10; p = p + 1) begin
            send_fast_pulse(p);
        end

        // Test async reset mid-pulse right while data_out == 1!
        @(posedge clk_slow);
        repeat (3) @(posedge clk_fast);
        data_in <= 1'b1;
        @(posedge clk_fast);
        data_in <= 1'b0;
        repeat (2) @(posedge clk_slow); // data_out is now 1!
        @(negedge clk_slow);
        rst_n <= 1'b0; // data_out MUST immediately drop to 0 asynchronously!
        @(posedge clk_slow);
        @(posedge clk_fast);
        rst_n <= 1'b1;
        repeat (2) @(posedge clk_slow);

        // Two more pulses after async reset to confirm clean recovery
        send_fast_pulse(2);
        send_fast_pulse(7);

        @(negedge clk_slow);
        #2 $finish;
    end

    always @(posedge clk_fast, negedge clk_fast) begin
        #1;
        stats1.clocks++;
        if (!tb_match) begin
            if (stats1.errors == 0) stats1.errortime = $time;
            stats1.errors++;
        end
    end

    always @(posedge clk_slow, negedge clk_slow) begin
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
