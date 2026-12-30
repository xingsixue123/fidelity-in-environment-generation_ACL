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

    logic       rst_n, set;
    logic [3:0] set_num;

    wire       zero_ref, zero_dut;
    wire [3:0] number_ref, number_dut;

    RefModule good1 (
        .clk     (clk),
        .rst_n   (rst_n),
        .set     (set),
        .set_num (set_num),
        .zero    (zero_ref),
        .number  (number_ref)
    );

    TopModule top_module1 (
        .clk     (clk),
        .rst_n   (rst_n),
        .set     (set),
        .set_num (set_num),
        .zero    (zero_dut),
        .number  (number_dut)
    );

    wire [4:0] ref_vec = {zero_ref, number_ref};
    wire [4:0] dut_vec = {zero_dut, number_dut};
    wire tb_match = (ref_vec === (ref_vec ^ dut_vec ^ ref_vec));

    integer seed;

    initial begin
        seed = 32'h2727_ABCD;
        rst_n = 1'b0; set = 1'b0; set_num = 4'd0;

        repeat (2) @(posedge clk);
        rst_n <= 1'b1;

        // 1. Free-run for 2 full hex cycles (34 cycles) - verifies initial zero pulse & 0..F->0 wrap
        repeat (34) @(posedge clk);

        // 2. Set to 0xE -> observes E, F, 0 (zero=1), 1
        @(posedge clk); set <= 1'b1; set_num <= 4'hE;
        @(posedge clk); set <= 1'b0; set_num <= 4'h5;
        repeat (5) @(posedge clk);

        // 3. Set to 0x0 -> verifies zero rises when 0 reaches number (1 cycle later)
        @(posedge clk); set <= 1'b1; set_num <= 4'h0;
        @(posedge clk); set <= 1'b0;
        repeat (4) @(posedge clk);

        // 4. Consecutive sets
        @(posedge clk); set <= 1'b1; set_num <= 4'hA;
        @(posedge clk); set <= 1'b1; set_num <= 4'h0;
        @(posedge clk); set <= 1'b1; set_num <= 4'hF;
        @(posedge clk); set <= 1'b0;
        repeat (5) @(posedge clk);

        // 5. Async reset while number != 0
        @(negedge clk);
        rst_n <= 1'b0;
        @(posedge clk);
        rst_n <= 1'b1;
        // 6. Async reset right when zero == 1 (1st edge after reset release sets zero=1!)
        @(posedge clk); // zero is now 1!
        @(negedge clk);
        rst_n <= 1'b0; // zero MUST immediately drop to 0 asynchronously!
        @(posedge clk);
        rst_n <= 1'b1;

        // 7. Set on very first edge after reset release
        set <= 1'b1; set_num <= 4'h7;
        @(posedge clk);
        set <= 1'b0;
        repeat (12) @(posedge clk);

        // 8. Randomized stress
        repeat (300) begin
            @(posedge clk);
            set     <= (($unsigned($random(seed)) % 7) == 0);
            set_num <= $random(seed);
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
