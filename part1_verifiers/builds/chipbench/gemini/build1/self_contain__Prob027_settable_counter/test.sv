`timescale 1 ps/1 ps

module tb();
    logic       clk = 0;
    logic       rst_n, set;
    logic [3:0] set_num;
    logic       zero_ref, zero_dut;
    logic [3:0] number_ref, number_dut;

    always #5 clk = ~clk;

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

    int errors = 0;
    int samples = 0;
    bit check_en = 0;

    always @(posedge clk, negedge clk) begin
        #4;
        if (check_en) begin
            samples++;
            if (!tb_match) begin
                if (errors < 15)
                    $display("Mismatch at time %0t: rst_n=%b set=%b snum=%h ref=(z=%b n=%h) dut=(z=%b n=%h)",
                             $time, rst_n, set, set_num, zero_ref, number_ref, zero_dut, number_dut);
                errors++;
            end
        end
    end

    initial begin
        rst_n   = 1'b1;
        set     = 1'b0;
        set_num = 4'd0;
        #1;
        rst_n   = 1'b0;
        #1;
        check_en = 1'b1;

        @(posedge clk);
        @(negedge clk);
        rst_n = 1'b1;

        // 1. Free-run across 2+ full hex cycles (0..F..0..F..0)
        repeat (36) @(posedge clk);

        // 2. Set to various values including 0 and F (check 1-cycle lag and zero flag!)
        set <= 1'b1; set_num <= 4'hA; @(posedge clk);
        set <= 1'b0; repeat (8) @(posedge clk); // wraps through F -> 0 -> 1

        set <= 1'b1; set_num <= 4'h0; @(posedge clk);
        set <= 1'b0; repeat (4) @(posedge clk);

        // Hold set=1 for multiple cycles with changing set_num
        set <= 1'b1; set_num <= 4'hF; @(posedge clk);
        set_num <= 4'h0; @(posedge clk);
        set_num <= 4'h5; @(posedge clk);
        set <= 1'b0; repeat (4) @(posedge clk);

        // 3. Mid-run async reset while zero==1 and while number!=0
        set <= 1'b1; set_num <= 4'h0; @(posedge clk);
        set <= 1'b0; @(posedge clk); // number=0, zero=1!
        @(negedge clk); #1;
        rst_n = 1'b0; // zero must drop to 0 immediately!
        @(posedge clk);
        @(negedge clk); #1;
        rst_n = 1'b1;
        repeat (5) @(posedge clk);

        // 4. Randomized stress
        repeat (150) begin
            set     <= ($urandom_range(0, 4) == 0);
            set_num <= $urandom_range(0, 15);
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
