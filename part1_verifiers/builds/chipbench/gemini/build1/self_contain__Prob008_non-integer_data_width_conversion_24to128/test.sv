`timescale 1 ps/1 ps

module tb();
    logic         clk = 0;
    logic         rst_n, valid_in;
    logic [23:0]  data_in;

    logic         valid_out_ref, valid_out_dut;
    logic [127:0] data_out_ref,  data_out_dut;

    always #5 clk = ~clk;

    RefModule good1 (
        .clk       (clk),
        .rst_n     (rst_n),
        .valid_in  (valid_in),
        .data_in   (data_in),
        .valid_out (valid_out_ref),
        .data_out  (data_out_ref)
    );

    TopModule top_module1 (
        .clk       (clk),
        .rst_n     (rst_n),
        .valid_in  (valid_in),
        .data_in   (data_in),
        .valid_out (valid_out_dut),
        .data_out  (data_out_dut)
    );

    wire [128:0] ref_vec = {valid_out_ref, data_out_ref};
    wire [128:0] dut_vec = {valid_out_dut, data_out_dut};
    wire tb_match = (ref_vec === (ref_vec ^ dut_vec ^ ref_vec));

    int errors = 0;
    int samples = 0;
    bit check_en = 0;

    always @(posedge clk, negedge clk) begin
        #4;
        if (check_en) begin
            samples++;
            if (!tb_match) begin
                if (errors < 10)
                    $display("Mismatch at time %0t: rst_n=%b vin=%b ref=(v=%b d=%h) dut=(v=%b d=%h)",
                             $time, rst_n, valid_in, valid_out_ref, data_out_ref, valid_out_dut, data_out_dut);
                errors++;
            end
        end
    end

    initial begin
        int i;
        rst_n    = 1'b1;
        valid_in = 1'b0;
        data_in  = 24'd0;
        #1;
        rst_n = 1'b0;
        #1;
        check_en = 1'b1;

        @(posedge clk);
        @(negedge clk);
        rst_n = 1'b1;

        // 1. Continuous 32 words (2 full 16-word macro-frames -> 6 outputs) with distinct byte tags
        for (i = 0; i < 32; i++) begin
            valid_in <= 1'b1;
            data_in  <= {i[7:0], (8'h80 + i[7:0]), (8'hFF - i[7:0])};
            @(posedge clk);
        end
        valid_in <= 1'b0;
        repeat (3) @(posedge clk);

        // 2. Interleaved valid_in=0 bubbles around cnt=5, 10, 15
        for (i = 0; i < 16; i++) begin
            valid_in <= 1'b1;
            data_in  <= $urandom & 24'hFF_FFFF;
            @(posedge clk);
            if (i == 4 || i == 5 || i == 10 || i == 15) begin
                valid_in <= 1'b0;
                data_in  <= 24'hAA_55AA;
                repeat (2) @(posedge clk);
            end
        end

        // 3. Mid-frame async reset (after 7 words, clears valid_out, data_out, cnt, shift reg)
        for (i = 0; i < 7; i++) begin
            valid_in <= 1'b1;
            data_in  <= 24'h112233 + i[23:0];
            @(posedge clk);
        end
        @(negedge clk); #1;
        rst_n = 1'b0;
        @(posedge clk);
        @(negedge clk); #1;
        rst_n = 1'b1;

        // 4. Randomized stream covering multiple full frames after reset
        repeat (150) begin
            valid_in <= ($urandom_range(0, 3) != 0);
            data_in  <= $urandom & 24'hFF_FFFF;
            @(posedge clk);
        end
        valid_in <= 1'b0;
        repeat (2) @(posedge clk);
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
