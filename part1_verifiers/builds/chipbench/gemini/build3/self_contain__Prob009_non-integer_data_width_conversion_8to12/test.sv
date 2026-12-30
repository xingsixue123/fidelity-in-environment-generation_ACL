`timescale 1ps/1ps

module tb;

    reg clk = 1'b0;
    always #5 clk = ~clk;

    reg       rst_n;
    reg       valid_in;
    reg [7:0] data_in;

    wire        valid_out_ref, valid_out_dut;
    wire [11:0] data_out_ref,  data_out_dut;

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

    wire [12:0] ref_vec = {valid_out_ref, data_out_ref};
    wire [12:0] dut_vec = {valid_out_dut, data_out_dut};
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

    task automatic step(input reg vin, input [7:0] din);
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
        data_in  <= 8'd0;

        @(posedge clk);
        check_en <= 1'b1;
        @(posedge clk);
        rst_n <= 1'b1;

        // 1. Continuous stream of 30 bytes (10 groups = 20 outputs)
        step(1'b1, 8'hA5);
        step(1'b1, 8'h3C);
        step(1'b1, 8'hF1);
        for (i = 0; i < 27; i = i + 1) begin
            step(1'b1, 8'h10 + (i[7:0] * 8'd7));
        end
        step(1'b0, 8'hFF);
        step(1'b0, 8'h00);

        // 2. Sparse stream with bubbles after byte 0, byte 1, and byte 2
        step(1'b1, 8'h12); // byte 0
        step(1'b0, 8'hEE);
        step(1'b0, 8'hDD);
        step(1'b1, 8'h34); // byte 1 -> out = 12'h123
        step(1'b0, 8'hCC); // valid_out drops, data_out holds 12'h123
        step(1'b0, 8'hBB);
        step(1'b1, 8'h56); // byte 2 -> out = 12'h456
        step(1'b0, 8'hAA); // valid_out drops, data_out holds 12'h456

        // 3. Single byte wait test (must wait for 2nd byte, never output early)
        step(1'b1, 8'h9A);
        step(1'b0, 8'h01);
        step(1'b0, 8'h02);
        step(1'b0, 8'h03);
        step(1'b1, 8'hBC); // out = 12'h9AB
        step(1'b1, 8'hDE); // out = 12'hCDE
        step(1'b0, 8'h00);

        // 4. Async reset mid-group (after 1 byte) -> partial byte discarded
        step(1'b1, 8'h77);
        @(negedge clk);
        rst_n <= 1'b0;
        @(posedge clk);
        rst_n <= 1'b1;
        step(1'b1, 8'h88); // must be treated as byte 0 -> NO valid_out!
        step(1'b1, 8'h99); // byte 1 -> out = 12'h889, valid_out=1

        // 5. Async reset while valid_out == 1 (after byte 1)
        @(negedge clk);
        rst_n <= 1'b0; // immediately clears valid_out and data_out
        @(posedge clk);
        rst_n <= 1'b1;
        step(1'b1, 8'hAB);
        step(1'b1, 8'hCD);
        step(1'b1, 8'hEF);

        // 6. Async reset while valid_out == 1 (after byte 2)
        @(negedge clk);
        rst_n <= 1'b0;
        @(posedge clk);
        rst_n <= 1'b1;

        // 7. Randomized stress (~300 cycles)
        seed = 32'h9080_1200;
        for (i = 0; i < 300; i = i + 1) begin
            rval = $random(seed);
            step(rval[8] | rval[9], rval[7:0]);
        end

        step(1'b0, 8'd0);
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
