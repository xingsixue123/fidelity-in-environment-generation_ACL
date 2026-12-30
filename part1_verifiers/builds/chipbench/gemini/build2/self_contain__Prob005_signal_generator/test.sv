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
    logic [1:0] wave_choice;

    wire [4:0] wave_ref;
    wire [4:0] wave_dut;

    RefModule good1 (
        .clk         (clk),
        .rst_n       (rst_n),
        .wave_choice (wave_choice),
        .wave        (wave_ref)
    );

    TopModule top_module1 (
        .clk         (clk),
        .rst_n       (rst_n),
        .wave_choice (wave_choice),
        .wave        (wave_dut)
    );

    wire tb_match = (wave_ref === (wave_ref ^ wave_dut ^ wave_ref));

    initial begin
        rst_n = 1'b0; wave_choice = 2'd0;

        repeat (2) @(posedge clk);
        rst_n <= 1'b1;

        // 1. Square wave from reset release (2.5 full periods = 50 cycles)
        repeat (50) @(posedge clk);

        // 2. Switch to sawtooth from non-zero / zero and run 2.5 periods (52 cycles)
        wave_choice <= 2'd1;
        repeat (52) @(posedge clk);

        // 3. Switch to triangle from mid-value (counts down to 0, then ramps 0->20->0->20)
        wave_choice <= 2'd2;
        repeat (90) @(posedge clk);

        // 4. Switch to square wave from mid-value (keeps value for 10 cycles, then 20 for 10, then 0 for 10)
        wave_choice <= 2'd0;
        repeat (35) @(posedge clk);

        // 5. Async reset mid-cycle while wave == 20
        @(negedge clk);
        rst_n <= 1'b0;
        wave_choice <= 2'd2; // triangle immediately from wave==0 -> counts up straight away!
        @(posedge clk);
        rst_n <= 1'b1;
        repeat (45) @(posedge clk);

        // 6. Async reset into sawtooth directly -> first clock after reset shows 1
        @(negedge clk);
        rst_n <= 1'b0;
        wave_choice <= 2'd1;
        @(posedge clk);
        rst_n <= 1'b1;
        repeat (25) @(posedge clk);

        // 7. Quick mode transitions among 0, 1, 2
        wave_choice <= 2'd2; repeat (12) @(posedge clk);
        wave_choice <= 2'd0; repeat (22) @(posedge clk);
        wave_choice <= 2'd1; repeat (8)  @(posedge clk);
        wave_choice <= 2'd2; repeat (30) @(posedge clk);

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
