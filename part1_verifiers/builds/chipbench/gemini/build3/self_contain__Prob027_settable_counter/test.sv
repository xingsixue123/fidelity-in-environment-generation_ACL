`timescale 1ps/1ps

module tb;

    reg clk = 1'b0;
    always #5 clk = ~clk;

    logic       rst_n;
    logic       set;
    logic [3:0] set_num;
    wire        zero_ref, zero_dut;
    wire  [3:0] number_ref, number_dut;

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

    int errors = 0;
    int samples = 0;
    bit check_en = 1'b0;

    wire [4:0] ref_vec = {zero_ref, number_ref};
    wire [4:0] dut_vec = {zero_dut, number_dut};
    wire tb_match = (ref_vec === (ref_vec ^ dut_vec ^ ref_vec));

    always @(posedge clk or negedge clk) begin
        #1;
        if (check_en) begin
            samples++;
            if (!tb_match) begin
                if (errors < 10)
                    $display("Mismatch at time %0t: rst_n=%b set=%b set_num=%h | ref=(zero=%b,num=%h) dut=(zero=%b,num=%h)",
                             $time, rst_n, set, set_num, zero_ref, number_ref, zero_dut, number_dut);
                errors++;
            end
        end
    end

    integer i, seed;

    initial begin
        rst_n   <= 1'b0;
        set     <= 1'b0;
        set_num <= 4'h0;

        @(posedge clk);
        check_en <= 1'b1;
        @(posedge clk);
        rst_n <= 1'b1;

        // First rising edge: number=0, zero=1; then count through full wrap 0..F..0..2
        repeat (20) @(posedge clk);

        // Set to 0 (verify 1-cycle latency to number=0, zero=1)
        set     <= 1'b1;
        set_num <= 4'h0;
        @(posedge clk);
        set     <= 1'b0;
        repeat (4) @(posedge clk);

        // Set to 0xF (verify wrap F -> 0 -> 1)
        set     <= 1'b1;
        set_num <= 4'hF;
        @(posedge clk);
        set     <= 1'b0;
        repeat (4) @(posedge clk);

        // Back-to-back sets with varying set_num including 0
        set     <= 1'b1;
        set_num <= 4'hA;
        @(posedge clk);
        set_num <= 4'h0;
        @(posedge clk);
        set_num <= 4'h5;
        @(posedge clk);
        set_num <= 4'hE;
        @(posedge clk);
        set     <= 1'b0;
        repeat (5) @(posedge clk);

        // Async reset at negedge clk while number is non-zero
        @(negedge clk);
        rst_n <= 1'b0;
        @(posedge clk);
        rst_n <= 1'b1;

        // Edge 1 after release: zero == 1, number == 0 -> async reset at negedge while zero == 1!
        @(posedge clk);
        @(negedge clk);
        rst_n <= 1'b0;
        @(posedge clk);
        rst_n   <= 1'b1;
        set     <= 1'b1;
        set_num <= 4'hC;
        @(posedge clk); // set active right on first cycle after reset release
        set     <= 1'b0;
        repeat (6) @(posedge clk);

        // Randomized stress with occasional async resets
        seed = 32'h2727_BEEF;
        for (i = 0; i < 250; i = i + 1) begin
            @(posedge clk);
            set     <= (({$random(seed)} % 5) == 0);
            set_num <= $random(seed);
            if ((({$random(seed)} % 41) == 0)) begin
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
