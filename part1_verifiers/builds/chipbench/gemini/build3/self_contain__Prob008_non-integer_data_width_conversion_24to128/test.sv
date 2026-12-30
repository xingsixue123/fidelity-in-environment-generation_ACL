`timescale 1ps/1ps

module tb;

    reg clk = 1'b0;
    always #5 clk = ~clk;

    reg        rst_n;
    reg        valid_in;
    reg [23:0] data_in;

    wire         valid_out_ref, valid_out_dut;
    wire [127:0] data_out_ref,  data_out_dut;

    RefModule u_ref (
        .clk       (clk),
        .rst_n     (rst_n),
        .valid_in  (valid_in),
        .data_in   (data_in),
        .valid_out (valid_out_ref),
        .data_out  (data_out_ref)
    );

    TopModule u_dut (
        .clk       (clk),
        .rst_n     (rst_n),
        .valid_in  (valid_in),
        .data_in   (data_in),
        .valid_out (valid_out_dut),
        .data_out  (data_out_dut)
    );

    int errors = 0;
    int samples = 0;
    bit check_en = 1'b0;

    wire [128:0] ref_vec = {valid_out_ref, data_out_ref};
    wire [128:0] dut_vec = {valid_out_dut, data_out_dut};
    wire tb_match = (ref_vec === (ref_vec ^ dut_vec ^ ref_vec));

    always @(posedge clk or negedge clk) begin
        #1;
        if (check_en) begin
            samples++;
            if (!tb_match) begin
                if (errors < 10)
                    $display("Mismatch at time %0t: rst_n=%b vin=%b din=%h | ref=(v=%b,d=%h) dut=(v=%b,d=%h)",
                             $time, rst_n, valid_in, data_in,
                             valid_out_ref, data_out_ref,
                             valid_out_dut, data_out_dut);
                errors++;
            end
        end
    end

    task automatic step(input reg vin, input [23:0] din);
        begin
            valid_in <= vin;
            data_in  <= din;
            @(posedge clk);
        end
    endtask

    integer i, seed;
    reg [31:0] rval;

    initial begin
        rst_n    <= 1'b0;
        valid_in <= 1'b0;
        data_in  <= 24'd0;

        @(posedge clk);
        check_en <= 1'b1;
        @(posedge clk);
        rst_n <= 1'b1;

        // 1. Continuous stream of 64 words (4 full 16-word groups = 12 outputs)
        for (i = 0; i < 64; i = i + 1) begin
            step(1'b1, {i[7:0], (8'hA0 + i[7:0]), (8'h5F ^ i[7:0])});
        end
        step(1'b0, 24'hDEAD_BE);
        step(1'b0, 24'hCAFE_BA);

        // 2. Sparse valid_in stream across 2 full groups (32 valid words) with bubbles at all key boundaries
        for (i = 0; i < 32; i = i + 1) begin
            step(1'b1, {8'hF0 ^ i[7:0], i[7:0], 8'h33 + i[7:0]});
            if ((i % 5) == 0 || (i % 16) == 4 || (i % 16) == 5 || (i % 16) == 9 || (i % 16) == 10 || (i % 16) == 14 || (i % 16) == 15) begin
                step(1'b0, 24'hFF_00_AA);
                step(1'b0, 24'h55_AA_FF);
            end
        end

        // 3. Async reset at negedge clk mid-group (at cnt==3)
        step(1'b1, 24'h112233);
        step(1'b1, 24'h445566);
        step(1'b1, 24'h778899);
        @(negedge clk);
        rst_n <= 1'b0;
        @(posedge clk);
        rst_n <= 1'b1;

        // Verify cnt restarted cleanly from 0 (6th word triggers first output)
        for (i = 0; i < 6; i = i + 1) begin
            step(1'b1, 24'h100001 + i[23:0]);
        end

        // 4. Async reset right while valid_out == 1 (after 6th word)
        @(negedge clk);
        rst_n <= 1'b0; // must clear valid_out and data_out immediately
        @(posedge clk);
        rst_n <= 1'b1;

        // 5. Async reset mid-second output (after 11 words, while valid_out == 1)
        for (i = 0; i < 11; i = i + 1) begin
            step(1'b1, 24'h200010 + i[23:0]);
        end
        @(negedge clk);
        rst_n <= 1'b0;
        @(posedge clk);
        rst_n <= 1'b1;

        // 6. Randomized stress (~300 cycles)
        seed = 32'h8824_1280;
        for (i = 0; i < 300; i = i + 1) begin
            rval = $random(seed);
            step(rval[24] | rval[25], rval[23:0]);
        end

        step(1'b0, 24'd0);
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
