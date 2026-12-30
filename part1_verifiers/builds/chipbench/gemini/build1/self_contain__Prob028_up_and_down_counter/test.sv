`timescale 1 ps/1 ps

module tb();
    logic       clk = 0;
    logic       rst_n, mode;
    logic [3:0] number_ref, number_dut;
    logic       zero_ref,   zero_dut;

    always #5 clk = ~clk;

    RefModule good1 (
        .clk    (clk),
        .rst_n  (rst_n),
        .mode   (mode),
        .number (number_ref),
        .zero   (zero_ref)
    );

    TopModule top_module1 (
        .clk    (clk),
        .rst_n  (rst_n),
        .mode   (mode),
        .number (number_dut),
        .zero   (zero_dut)
    );

    wire [4:0] ref_vec = {zero_ref, number_ref};
    wire [4:0] dut_vec = {zero_dut, number_dut};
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
                    $display("Mismatch at time %0t: rst_n=%b mode=%b ref=(z=%b n=%0d) dut=(z=%b n=%0d)",
                             $time, rst_n, mode, zero_ref, number_ref, zero_dut, number_dut);
                errors++;
            end
        end
    end

    initial begin
        rst_n = 1'b1;
        mode  = 1'b1;
        #1;
        rst_n = 1'b0;
        #1;
        check_en = 1'b1;

        @(posedge clk);
        @(negedge clk);
        rst_n = 1'b1;

        // 1. Count UP across 2.5 decimal cycles (0..9..0..9..5)
        mode <= 1'b1;
        repeat (25) @(posedge clk);

        // 2. Count DOWN across 2.5 decimal cycles (5..0..9..0..9..)
        mode <= 1'b0;
        repeat (25) @(posedge clk);

        // 3. Switch mode back and forth around 0 and 9 boundaries
        mode <= 1'b1; repeat (10) @(posedge clk);
        mode <= 1'b0; repeat (3)  @(posedge clk);
        mode <= 1'b1; repeat (4)  @(posedge clk);
        mode <= 1'b0; repeat (4)  @(posedge clk);

        // 4. Mid-run async reset when number!=0 and right after zero==1
        @(negedge clk); #1;
        rst_n = 1'b0;
        mode  = 1'b0; // count down immediately after reset (0 -> 9 with zero=1!)
        @(posedge clk);
        @(negedge clk); #1;
        rst_n = 1'b1;
        repeat (15) @(posedge clk);

        // 5. Randomized mode switching
        repeat (150) begin
            mode <= $urandom_range(0, 1);
            @(posedge clk);
        end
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
