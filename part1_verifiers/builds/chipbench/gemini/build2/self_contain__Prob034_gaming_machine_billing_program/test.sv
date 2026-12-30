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

    logic       rst_n, set, boost;
    logic [9:0] money;

    wire [9:0] remain_ref, remain_dut;
    wire       yellow_ref, red_ref;
    wire       yellow_dut, red_dut;

    RefModule good1 (
        .clk    (clk),
        .rst_n  (rst_n),
        .money  (money),
        .set    (set),
        .boost  (boost),
        .remain (remain_ref),
        .yellow (yellow_ref),
        .red    (red_ref)
    );

    TopModule top_module1 (
        .clk    (clk),
        .rst_n  (rst_n),
        .money  (money),
        .set    (set),
        .boost  (boost),
        .remain (remain_dut),
        .yellow (yellow_dut),
        .red    (red_dut)
    );

    wire [11:0] ref_vec = {remain_ref, yellow_ref, red_ref};
    wire [11:0] dut_vec = {remain_dut, yellow_dut, red_dut};
    wire tb_match = (ref_vec === (ref_vec ^ dut_vec ^ ref_vec));

    integer seed;
    logic       next_set;
    logic [9:0] next_money;

    initial begin
        seed = 32'h3434_EFEF;
        rst_n = 1'b0; set = 1'b0; boost = 1'b0; money = 10'd0;

        repeat (2) @(posedge clk);
        rst_n <= 1'b1;

        // 1. After reset with remain==0: red rises on 1st edge, remain holds 0 (no underflow)
        repeat (3) @(posedge clk);

        // 2. Charge 15 in normal mode (no deduction on charge cycle!) and drain to 0
        @(posedge clk); set <= 1'b1; money <= 10'd15; boost <= 1'b0;
        @(posedge clk); set <= 1'b0; money <= 10'd0;
        repeat (19) @(posedge clk); // walks through 15..10 (no warn), 9..1 (yellow), 0 (red), holds 0

        // 3. Charge 13 in boost mode (set takes priority over boost deduction!) and drain to 1
        @(posedge clk); set <= 1'b1; money <= 10'd13; boost <= 1'b1;
        @(posedge clk); set <= 1'b0; money <= 10'd0;
        repeat (10) @(posedge clk); // 13->11->9->7->5->3->1, holds 1 (both yellow=1 AND red=1!)

        // 4. Switch boost 1->0 while remain==1 -> deducts 1 -> 0
        @(posedge clk); boost <= 1'b0;
        repeat (3) @(posedge clk);

        // 5. Recharge during gameplay while boost=1
        @(posedge clk); set <= 1'b1; money <= 10'd20; boost <= 1'b1;
        @(posedge clk); set <= 1'b0;
        repeat (4) @(posedge clk); // 20->18->16->14->12
        @(posedge clk); set <= 1'b1; money <= 10'd5; // 12->17 (no -2!)
        @(posedge clk); set <= 1'b0;
        repeat (6) @(posedge clk);

        // 6. Async reset mid-cycle while remain > 0 and yellow == 1
        @(negedge clk);
        rst_n <= 1'b0; // remain, yellow, red MUST all go 0 immediately!
        @(posedge clk);
        rst_n <= 1'b1;
        repeat (2) @(posedge clk);

        // 7. Randomized stress (preventing 10-bit overflow beyond 1023)
        repeat (300) begin
            @(posedge clk);
            next_set   = (($unsigned($random(seed)) % 10) == 0);
            next_money = ($unsigned($random(seed))) % 30;
            if (next_set && (remain_ref + next_money > 10'd1000)) begin
                next_set = 1'b0;
            end
            set   <= next_set;
            money <= next_money;
            boost <= $random(seed);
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
