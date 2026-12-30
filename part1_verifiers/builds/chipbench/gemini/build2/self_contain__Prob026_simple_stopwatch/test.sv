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

    logic       rst_n;
    wire  [5:0] second_ref, minute_ref;
    wire  [5:0] second_dut, minute_dut;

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

    wire [11:0] ref_vec = {minute_ref, second_ref};
    wire [11:0] dut_vec = {minute_dut, second_dut};
    wire tb_match = (ref_vec === (ref_vec ^ dut_vec ^ ref_vec));

    initial begin
        rst_n = 1'b0;
        repeat (2) @(posedge clk);
        rst_n <= 1'b1;

        // Run past 2 full minutes (130 cycles) then test async mid-run reset
        repeat (130) @(posedge clk);
        @(negedge clk);
        rst_n <= 1'b0; // both counters MUST immediately reset to 0 asynchronously!
        @(posedge clk);
        rst_n <= 1'b1;

        // Run all the way to minute == 60 (3601 cycles) plus 25 extra cycles to verify pause at minute==60
        repeat (3630) @(posedge clk);

        // Async reset from paused state (minute==60) and verify restart
        @(negedge clk);
        rst_n <= 1'b0;
        @(posedge clk);
        rst_n <= 1'b1;
        repeat (125) @(posedge clk);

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
