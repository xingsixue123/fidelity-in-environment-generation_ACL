`timescale 1 ps/1 ps

module tb();
    logic       clk = 0;
    logic       rst_n;
    logic [1:0] wave_choice;
    logic [4:0] wave_ref, wave_dut;

    always #5 clk = ~clk;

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

    int errors = 0;
    int samples = 0;
    bit check_en = 0;

    always @(posedge clk, negedge clk) begin
        #4;
        if (check_en) begin
            samples++;
            if (!tb_match) begin
                if (errors < 10)
                    $display("Mismatch at time %0t: rst_n=%b choice=%0d ref=%0d dut=%0d",
                             $time, rst_n, wave_choice, wave_ref, wave_dut);
                errors++;
            end
        end
    end

    initial begin
        rst_n = 1'b1;
        wave_choice = 2'd0;
        #1;
        rst_n = 1'b0;
        #1;
        check_en = 1'b1;

        @(posedge clk);
        @(negedge clk);
        rst_n = 1'b1;

        // 1. Square wave from reset for 2.5 periods (50 cycles)
        wave_choice <= 2'd0;
        repeat (50) @(posedge clk);

        // 2. Switch to sawtooth from current wave value, run 2.5 cycles (55 cycles)
        wave_choice <= 2'd1;
        repeat (55) @(posedge clk);

        // 3. Switch to triangle from mid-value (must count DOWN to 0 first, then up to 20, then down)
        wave_choice <= 2'd2;
        repeat (65) @(posedge clk);

        // 4. Switch to square from a non-zero wave value (holds value for 10 cycles, then 20, then 0)
        wave_choice <= 2'd0;
        repeat (45) @(posedge clk);

        // 5. Async reset while wave is non-zero (must clear to 0 immediately)
        wave_choice <= 2'd1;
        repeat (10) @(posedge clk);
        @(negedge clk); #1;
        rst_n = 1'b0;
        @(posedge clk);
        @(negedge clk); #1;
        rst_n = 1'b1;

        // 6. Triangle starting straight from wave == 0 (must count UP straight away!)
        wave_choice <= 2'd2;
        repeat (50) @(posedge clk);

        // 7. Reset and start sawtooth immediately (first edge must show 1)
        @(negedge clk); #1;
        rst_n = 1'b0;
        wave_choice = 2'd1;
        @(posedge clk);
        @(negedge clk); #1;
        rst_n = 1'b1;
        repeat (25) @(posedge clk);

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
