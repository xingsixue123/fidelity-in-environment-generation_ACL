`timescale 1ps/1ps

module tb;

    reg clk = 1'b0;
    always #5 clk = ~clk;

    reg rst_n;
    reg valid_a;
    reg data_a;

    wire       ready_a_ref, ready_a_dut;
    wire       valid_b_ref, valid_b_dut;
    wire [5:0] data_b_ref,  data_b_dut;

    RefModule u_ref (
        .clk     (clk),
        .rst_n   (rst_n),
        .valid_a (valid_a),
        .data_a  (data_a),
        .ready_a (ready_a_ref),
        .valid_b (valid_b_ref),
        .data_b  (data_b_ref)
    );

    TopModule u_dut (
        .clk     (clk),
        .rst_n   (rst_n),
        .valid_a (valid_a),
        .data_a  (data_a),
        .ready_a (ready_a_dut),
        .valid_b (valid_b_dut),
        .data_b  (data_b_dut)
    );

    int errors = 0;
    int samples = 0;
    bit check_en = 1'b0;

    wire [7:0] ref_vec = {ready_a_ref, valid_b_ref, data_b_ref};
    wire [7:0] dut_vec = {ready_a_dut, valid_b_dut, data_b_dut};
    wire tb_match = (ref_vec === (ref_vec ^ dut_vec ^ ref_vec));

    always @(posedge clk or negedge clk) begin
        #1;
        if (check_en) begin
            samples++;
            if (!tb_match) begin
                if (errors < 10)
                    $display("Mismatch at time %0t: rst_n=%b va=%b da=%b | ref=(ra=%b,vb=%b,db=%b) dut=(ra=%b,vb=%b,db=%b)",
                             $time, rst_n, valid_a, data_a,
                             ready_a_ref, valid_b_ref, data_b_ref,
                             ready_a_dut, valid_b_dut, data_b_dut);
                errors++;
            end
        end
    end

    task automatic step(input reg va, input reg da);
        begin
            valid_a <= va;
            data_a  <= da;
            @(posedge clk);
        end
    endtask

    task automatic send_word_lsb_first(input [5:0] word);
        integer k;
        begin
            for (k = 0; k < 6; k = k + 1) begin
                step(1'b1, word[k]);
            end
        end
    endtask

    integer i, seed;
    reg [31:0] rval;

    initial begin
        rst_n   <= 1'b0;
        valid_a <= 1'b0;
        data_a  <= 1'b0;

        @(posedge clk);
        check_en <= 1'b1;
        @(posedge clk);
        rst_n <= 1'b1;

        // 1. valid_a=1 on 1st edge after reset release (while ready_a == 0): MUST BE IGNORED!
        step(1'b1, 1'b1);
        // Now ready_a == 1; send known 6-bit word 6'b101100 (LSB first: 0,0,1,1,0,1)
        send_word_lsb_first(6'b101100);
        // Idle cycles: valid_b must drop to 0, data_b must hold 6'b101100
        step(1'b0, 1'b1);
        step(1'b0, 1'b0);

        // 2. Continuous back-to-back stream of words
        send_word_lsb_first(6'b000001);
        send_word_lsb_first(6'b100000);
        send_word_lsb_first(6'b101010);
        send_word_lsb_first(6'b010101);
        send_word_lsb_first(6'b111111);
        send_word_lsb_first(6'b000000);
        send_word_lsb_first(6'b110010);
        step(1'b0, 1'b0);

        // 3. Sparse stream with bubbles between every bit
        step(1'b1, 1'b1); // bit 0
        step(1'b0, 1'b0);
        step(1'b1, 1'b0); // bit 1
        step(1'b0, 1'b1);
        step(1'b0, 1'b1);
        step(1'b1, 1'b1); // bit 2
        step(1'b1, 1'b1); // bit 3
        step(1'b0, 1'b0);
        step(1'b1, 1'b0); // bit 4
        step(1'b0, 1'b1);
        step(1'b1, 1'b1); // bit 5 -> 6'b101101
        step(1'b0, 1'b0);
        step(1'b0, 1'b1);

        // 4. Async reset mid-word (after 3 bits), then verify partial word discarded and ready_a=0 on 1st edge
        step(1'b1, 1'b1);
        step(1'b1, 1'b0);
        step(1'b1, 1'b1);
        @(negedge clk);
        rst_n <= 1'b0;
        @(posedge clk);
        rst_n <= 1'b1;
        step(1'b1, 1'b1); // ignored (ready_a == 0)
        send_word_lsb_first(6'b011011);

        // 5. Async reset while valid_b == 1
        @(negedge clk);
        rst_n <= 1'b0;    // clears ready_a, valid_b, data_b immediately
        @(posedge clk);
        rst_n <= 1'b1;
        step(1'b0, 1'b0); // ready_a rises here
        send_word_lsb_first(6'b100110);

        // 6. Random stress (~400 cycles)
        seed = 32'h6006_CAFE;
        for (i = 0; i < 400; i = i + 1) begin
            rval = $random(seed);
            step(rval[1] | rval[2], rval[0]);
        end

        step(1'b0, 1'b0);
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
