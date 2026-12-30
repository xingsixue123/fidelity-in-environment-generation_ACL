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

    logic rst_n, pass_request;

    wire [7:0] clock_ref, clock_dut;
    wire       red_ref, yellow_ref, green_ref;
    wire       red_dut, yellow_dut, green_dut;

    RefModule good1 (
        .clk          (clk),
        .rst_n        (rst_n),
        .pass_request (pass_request),
        .clock        (clock_ref),
        .red          (red_ref),
        .yellow       (yellow_ref),
        .green        (green_ref)
    );

    TopModule top_module1 (
        .clk          (clk),
        .rst_n        (rst_n),
        .pass_request (pass_request),
        .clock        (clock_dut),
        .red          (red_dut),
        .yellow       (yellow_dut),
        .green        (green_dut)
    );

    wire [10:0] ref_vec = {clock_ref, red_ref, yellow_ref, green_ref};
    wire [10:0] dut_vec = {clock_dut, red_dut, yellow_dut, green_dut};
    wire tb_match = (ref_vec === (ref_vec ^ dut_vec ^ ref_vec));

    initial begin
        rst_n = 1'b0; pass_request = 1'b0;

        repeat (2) @(posedge clk);
        rst_n <= 1'b1;

        // 1. Run 2 full normal cycles without pass_request:
        //    startup(2) + 2 * (RED 10 + GREEN 60 + YELLOW 5) = 152 cycles
        repeat (152) @(posedge clk);

        // 2. Test pass_request during RED (must be ignored!)
        pass_request <= 1'b1;
        repeat (4) @(posedge clk);
        pass_request <= 1'b0;
        repeat (10) @(posedge clk);

        // 3. Now in GREEN with clock > 10: pulse pass_request -> shortens remaining green to 10!
        pass_request <= 1'b1;
        @(posedge clk);
        pass_request <= 1'b0;
        // Wait until clock == 10, then pulse pass_request at clock <= 10 (must NOT reset back to 10!)
        repeat (3) @(posedge clk);
        pass_request <= 1'b1;
        repeat (3) @(posedge clk);
        pass_request <= 1'b0;

        // Wait through YELLOW and test pass_request during YELLOW (must be ignored!)
        repeat (5) @(posedge clk);
        pass_request <= 1'b1;
        repeat (3) @(posedge clk);
        pass_request <= 1'b0;

        // Wait into next GREEN and test pass_request right at boundary clock == 11 vs clock == 10
        while (!green_ref) @(posedge clk);
        while (clock_ref > 8'd12) @(posedge clk);
        // clock == 11 on next edge -> shortens to 10
        pass_request <= 1'b1;
        @(posedge clk);
        pass_request <= 1'b0;
        repeat (20) @(posedge clk);

        // 4. Async reset mid-cycle while GREEN is on (all lights MUST go 0 and clock MUST go 10 immediately!)
        while (!green_ref) @(posedge clk);
        repeat (5) @(posedge clk);
        @(negedge clk);
        rst_n <= 1'b0;
        @(posedge clk);
        rst_n <= 1'b1;
        // Verify full restart sequence (2 idle edges -> RED 10 -> GREEN 60 -> YELLOW 5 -> RED)
        repeat (85) @(posedge clk);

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
