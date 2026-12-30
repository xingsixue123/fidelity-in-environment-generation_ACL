`timescale 1 ps/1 ps

module tb();
    logic        clk = 0;
    logic        rst_n, valid_in;
    logic [7:0]  data_in;
    logic        valid_out_ref, valid_out_dut;
    logic [15:0] data_out_ref,  data_out_dut;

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

    wire [16:0] ref_vec = {valid_out_ref, data_out_ref};
    wire [16:0] dut_vec = {valid_out_dut, data_out_dut};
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
                    $display("Mismatch at time %0t: rst_n=%b vin=%b din=%h ref=(v=%b d=%h) dut=(v=%b d=%h)",
                             $time, rst_n, valid_in, data_in, valid_out_ref, data_out_ref, valid_out_dut, data_out_dut);
                errors++;
            end
        end
    end

    initial begin
        rst_n    = 1'b1;
        valid_in = 1'b0;
        data_in  = 8'd0;
        #1;
        rst_n = 1'b0;
        #1;
        check_en = 1'b1;

        @(posedge clk);
        @(negedge clk);
        rst_n = 1'b1;

        // 1. Single byte then idle cycles (must wait without valid_out or changing data_out)
        valid_in <= 1'b1; data_in <= 8'hAA; @(posedge clk);
        valid_in <= 1'b0; data_in <= 8'h55; repeat (3) @(posedge clk);
        // Second byte completes pair -> 16'hAA55
        valid_in <= 1'b1; data_in <= 8'h55; @(posedge clk);
        valid_in <= 1'b0; repeat (3) @(posedge clk);

        // 2. Back-to-back continuous pairs
        valid_in <= 1'b1;
        data_in <= 8'h12; @(posedge clk);
        data_in <= 8'h34; @(posedge clk);
        data_in <= 8'h56; @(posedge clk);
        data_in <= 8'h78; @(posedge clk);
        data_in <= 8'hDE; @(posedge clk);
        data_in <= 8'hAD; @(posedge clk);

        // 3. Mid-pair async reset (must discard pending first byte and clear outputs immediately)
        data_in <= 8'hBE; @(posedge clk);
        @(negedge clk); #1;
        rst_n = 1'b0;
        @(posedge clk);
        @(negedge clk); #1;
        rst_n = 1'b1;

        // 4. Randomized stress
        repeat (200) begin
            valid_in <= ($urandom_range(0, 2) != 0);
            data_in  <= $urandom_range(0, 255);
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
