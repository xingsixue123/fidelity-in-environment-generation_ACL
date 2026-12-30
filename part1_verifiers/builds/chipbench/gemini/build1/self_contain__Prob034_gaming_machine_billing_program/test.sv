`timescale 1 ps/1 ps

module tb();
    logic       clk = 0;
    logic       rst_n;
    logic [9:0] money;
    logic       set, boost;
    logic [9:0] remain_ref, remain_dut;
    logic       yellow_ref, red_ref;
    logic       yellow_dut, red_dut;

    always #5 clk = ~clk;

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

    int errors = 0;
    int samples = 0;
    bit check_en = 0;

    always @(posedge clk, negedge clk) begin
        #4;
        if (check_en) begin
            samples++;
            if (!tb_match) begin
                if (errors < 15)
                    $display("Mismatch at time %0t: rst_n=%b set=%b boost=%b m=%0d ref=(rem=%0d y=%b r=%b) dut=(rem=%0d y=%b r=%b)",
                             $time, rst_n, set, boost, money,
                             remain_ref, yellow_ref, red_ref, remain_dut, yellow_dut, red_dut);
                errors++;
            end
        end
    end

    initial begin
        rst_n = 1'b1;
        money = 10'd0;
        set   = 1'b0;
        boost = 1'b0;
        #1;
        rst_n = 1'b0;
        #1;
        check_en = 1'b1;

        @(posedge clk);
        @(negedge clk);
        rst_n = 1'b1;

        // 1. Stay at remain=0 for 3 cycles (red rises on 1st edge after reset, remain holds at 0!)
        repeat (3) @(posedge clk);

        // 2. Charge 12 yuan in normal mode, watch 12->11->10->9(yellow)->...->1->0(red), hold at 0
        set <= 1'b1; money <= 10'd12; @(posedge clk);
        set <= 1'b0; money <= 10'd0;
        repeat (16) @(posedge clk);

        // 3. Charge 11 yuan with boost=1 (no deduction on set cycle!), then drain by 2 -> 9,7,5,3,1 (holds at 1 with yellow=1 & red=1!)
        boost <= 1'b1;
        set <= 1'b1; money <= 10'd11; @(posedge clk);
        set <= 1'b0; money <= 10'd0;
        repeat (8) @(posedge clk);

        // 4. Switch boost=0 while remain==1 -> deducts to 0, red clears for 1 cycle then asserts!
        boost <= 1'b0;
        repeat (4) @(posedge clk);

        // 5. Recharge during gameplay (continuous charging)
        set <= 1'b1; money <= 10'd5; @(posedge clk);
        set <= 1'b1; money <= 10'd7; @(posedge clk);
        set <= 1'b0; money <= 10'd0;
        repeat (5) @(posedge clk);
        set <= 1'b1; boost <= 1'b1; money <= 10'd20; @(posedge clk);
        set <= 1'b0;
        repeat (10) @(posedge clk);

        // 6. Mid-run async reset while remain>0 and yellow==1
        @(negedge clk); #1;
        rst_n = 1'b0;
        @(posedge clk);
        @(negedge clk); #1;
        rst_n = 1'b1;

        // 7. Randomized stress (keep remain well below 10-bit overflow)
        repeat (200) begin
            boost <= $urandom_range(0, 1);
            if (remain_ref < 10'd200 && $urandom_range(0, 9) == 0) begin
                set   <= 1'b1;
                money <= $urandom_range(1, 30);
            end else begin
                set   <= 1'b0;
                money <= $urandom_range(0, 100);
            end
            @(posedge clk);
        end
        set <= 1'b0;
        repeat (3) @(posedge clk);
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
