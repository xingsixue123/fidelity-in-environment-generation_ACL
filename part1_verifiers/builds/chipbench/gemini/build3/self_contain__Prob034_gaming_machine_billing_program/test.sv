`timescale 1ps/1ps

module tb;

    reg clk = 1'b0;
    always #5 clk = ~clk;

    logic       rst_n;
    logic [9:0] money;
    logic       set;
    logic       boost;
    wire  [9:0] remain_ref, remain_dut;
    wire        yellow_ref, yellow_dut;
    wire        red_ref, red_dut;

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

    int errors = 0;
    int samples = 0;
    bit check_en = 1'b0;

    wire [11:0] ref_vec = {remain_ref, yellow_ref, red_ref};
    wire [11:0] dut_vec = {remain_dut, yellow_dut, red_dut};
    wire tb_match = (ref_vec === (ref_vec ^ dut_vec ^ ref_vec));

    always @(posedge clk or negedge clk) begin
        #1;
        if (check_en) begin
            samples++;
            if (!tb_match) begin
                if (errors < 10)
                    $display("Mismatch at time %0t: rst_n=%b set=%b boost=%b money=%0d | ref=(rem=%0d,Y=%b,R=%b) dut=(rem=%0d,Y=%b,R=%b)",
                             $time, rst_n, set, boost, money,
                             remain_ref, yellow_ref, red_ref,
                             remain_dut, yellow_dut, red_dut);
                errors++;
            end
        end
    end

    integer i, seed;
    logic       r_set, r_boost;
    logic [9:0] r_money;

    initial begin
        rst_n <= 1'b0;
        money <= 10'd0;
        set   <= 1'b0;
        boost <= 1'b0;

        @(posedge clk);
        check_en <= 1'b1;
        @(posedge clk);
        rst_n <= 1'b1;

        // 1. Hold at 0 in normal mode (verify red=1, yellow=0, remain stays 0)
        repeat (3) @(posedge clk);

        // 2. Normal drain from 15 -> 0 (crosses 10, 9, 1, 0)
        set   <= 1'b1;
        money <= 10'd15;
        boost <= 1'b0;
        @(posedge clk);
        set   <= 1'b0;
        money <= 10'd0;
        repeat (19) @(posedge clk);

        // 3. Boost drain from odd balance 11 -> 1 (holds at 1 with BOTH yellow=1 and red=1!)
        set   <= 1'b1;
        money <= 10'd11;
        boost <= 1'b1; // Also tests set=1 with boost=1 (no deduction on set cycle!)
        @(posedge clk);
        set   <= 1'b0;
        money <= 10'd0;
        repeat (10) @(posedge clk);

        // Async reset at negedge clk while remain==1, yellow==1, red==1!
        @(negedge clk);
        rst_n <= 1'b0;
        @(posedge clk);
        rst_n <= 1'b1;

        // 4. Boost drain from even balance 12 -> 0
        set   <= 1'b1;
        money <= 10'd12;
        boost <= 1'b0;
        @(posedge clk);
        set   <= 1'b0;
        boost <= 1'b1;
        repeat (10) @(posedge clk);

        // 5. Recharge mid-game in normal mode and boost mode (near max 1023 without overflow)
        set   <= 1'b1;
        money <= 10'd1000;
        boost <= 1'b0;
        @(posedge clk);
        set   <= 1'b1;
        money <= 10'd23; // remain -> 1023
        boost <= 1'b1;
        @(posedge clk);
        set   <= 1'b0;
        money <= 10'd0;
        repeat (5) @(posedge clk); // 1023 -> 1021 -> 1019 -> ...

        // Reset before randomized stress
        @(negedge clk);
        rst_n <= 1'b0;
        @(posedge clk);
        rst_n <= 1'b1;

        // 6. Randomized stress (strictly keep remain + money <= 1023)
        seed = 32'h3434_C0DE;
        for (i = 0; i < 250; i = i + 1) begin
            r_boost = $random(seed);
            r_set   = (({$random(seed)} % 12) == 0) && (remain_ref <= 10'd700);
            r_money = ({$random(seed)} % 30);

            boost <= r_boost;
            set   <= r_set;
            money <= r_money;
            @(posedge clk);

            if ((({$random(seed)} % 53) == 0)) begin
                @(negedge clk);
                rst_n <= 1'b0;
                @(posedge clk);
                rst_n <= 1'b1;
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
