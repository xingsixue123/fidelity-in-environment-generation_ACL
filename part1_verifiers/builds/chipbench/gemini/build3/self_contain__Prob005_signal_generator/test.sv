`timescale 1ps/1ps

module tb;

    reg clk = 1'b0;
    always #5 clk = ~clk;

    reg       rst_n;
    reg [1:0] wave_choice;

    wire [4:0] wave_ref;
    wire [4:0] wave_dut;

    RefModule u_ref (
        .clk         (clk),
        .rst_n       (rst_n),
        .wave_choice (wave_choice),
        .wave        (wave_ref)
    );

    TopModule u_dut (
        .clk         (clk),
        .rst_n       (rst_n),
        .wave_choice (wave_choice),
        .wave        (wave_dut)
    );

    int errors = 0;
    int samples = 0;
    bit check_en = 1'b0;

    wire tb_match = (wave_ref === (wave_ref ^ wave_dut ^ wave_ref));

    always @(posedge clk or negedge clk) begin
        #1;
        if (check_en) begin
            samples++;
            if (!tb_match) begin
                if (errors < 10)
                    $display("Mismatch at time %0t: rst_n=%b choice=%0d | ref=%0d dut=%0d",
                             $time, rst_n, wave_choice, wave_ref, wave_dut);
                errors++;
            end
        end
    end

    task automatic run_mode(input [1:0] mode, input integer cycles);
        integer k;
        begin
            wave_choice <= mode;
            for (k = 0; k < cycles; k = k + 1) begin
                @(posedge clk);
            end
        end
    endtask

    task automatic async_reset_mid(input [1:0] mode_after);
        begin
            @(negedge clk);
            rst_n <= 1'b0;
            @(posedge clk);
            rst_n       <= 1'b1;
            wave_choice <= mode_after;
        end
    endtask

    integer i, seed, dwell;
    reg [31:0] rval;
    reg [1:0]  next_mode;

    initial begin
        rst_n       <= 1'b0;
        wave_choice <= 2'd0;

        @(posedge clk);
        check_en <= 1'b1;
        @(posedge clk);
        rst_n <= 1'b1;

        // 1. Square wave (choice=0) from reset for >2.5 full periods (55 cycles)
        run_mode(2'd0, 55);

        // 2. Async reset while wave == 20 (square high), then sawtooth (choice=1) for >2.5 periods (55 cycles)
        // Currently at cycle 55: 10..19(20), 20..29(0), 30..39(20), 40..49(0), 50..59(20) -> wave is 20!
        async_reset_mid(2'd1);
        run_mode(2'd1, 55);

        // 3. Async reset while sawtooth is non-zero, then triangle (choice=2) from wave==0 for >2.5 periods (100 cycles)
        async_reset_mid(2'd2);
        run_mode(2'd2, 100);

        // 4. Test all 6 ordered mode switches at intermediate non-zero values:
        //    0->1, 1->2, 2->0, 0->2, 2->1, 1->0
        async_reset_mid(2'd1);
        run_mode(2'd1, 7);   // wave == 7
        run_mode(2'd0, 15);  // 1->0 at wave=7: holds 7 for 10 clks, then 20 for 5 clks
        run_mode(2'd1, 5);   // 0->1 at wave=20: wraps to 0, then 1,2,3,4
        run_mode(2'd2, 10);  // 1->2 at wave=4: counts down 3,2,1,0 then up 1,2,3,4,5,6
        run_mode(2'd0, 12);  // 2->0 at wave=6: holds 6 for 10 clks, then 20 for 2 clks
        run_mode(2'd2, 8);   // 0->2 at wave=20: counts down 19..12
        run_mode(2'd1, 5);   // 2->1 at wave=12: counts up 13..17

        // 5. Test boundary switches at wave == 0 and wave == 20
        // Sawtooth reaches 20 after 3 more clocks (18,19,20)
        run_mode(2'd1, 3);   // wave == 20
        run_mode(2'd2, 25);  // 1->2 at wave=20: down 19..0 then up 1..5
        run_mode(2'd1, 16);  // 2->1: 6..20, then wraps to 0!
        run_mode(2'd2, 5);   // 1->2 at wave=0: counts up straight away 1,2,3,4,5!
        run_mode(2'd1, 15);  // reaches wave=20
        run_mode(2'd0, 22);  // 1->0 at wave=20: holds 20 for 10, then 20 for 10, then 0 for 2!
        run_mode(2'd2, 20);  // 0->2 at wave=0: counts up 1..20!
        run_mode(2'd0, 12);  // 2->0 at wave=20!
        run_mode(2'd2, 1);   // 0->2 at wave=20 -> wave=19
        run_mode(2'd1, 2);   // 2->1: wave=20, then wave=0
        run_mode(2'd0, 12);  // 1->0 at wave=0

        // 6. Test switching 1->2 at wave == 1 (boundary near 0)
        async_reset_mid(2'd1);
        run_mode(2'd1, 1);   // wave == 1
        run_mode(2'd2, 6);   // down to 0, then up 1..5

        // 7. Test switching 1->2 at wave == 19 (boundary near 20)
        async_reset_mid(2'd1);
        run_mode(2'd1, 19);  // wave == 19
        run_mode(2'd2, 6);   // down 18..13

        // 8. Async reset during triangle non-zero
        async_reset_mid(2'd2);
        run_mode(2'd2, 15);

        // 9. Randomized mode switches (ONLY wave_choice in {0, 1, 2})
        seed = 32'h55AA_7788;
        for (i = 0; i < 40; i = i + 1) begin
            rval      = $random(seed);
            next_mode = rval % 3;
            dwell     = (rval[15:8] % 25) + 1;
            run_mode(next_mode, dwell);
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
