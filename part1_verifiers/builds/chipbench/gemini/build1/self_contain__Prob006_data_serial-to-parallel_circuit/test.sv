`timescale 1 ps/1 ps

module tb();
    logic       clk = 0;
    logic       rst_n, valid_a, data_a;
    logic       ready_a_ref, valid_b_ref;
    logic [5:0] data_b_ref;
    logic       ready_a_dut, valid_b_dut;
    logic [5:0] data_b_dut;

    always #5 clk = ~clk;

    RefModule good1 (
        .clk     (clk),
        .rst_n   (rst_n),
        .valid_a (valid_a),
        .data_a  (data_a),
        .ready_a (ready_a_ref),
        .valid_b (valid_b_ref),
        .data_b  (data_b_ref)
    );

    TopModule top_module1 (
        .clk     (clk),
        .rst_n   (rst_n),
        .valid_a (valid_a),
        .data_a  (data_a),
        .ready_a (ready_a_dut),
        .valid_b (valid_b_dut),
        .data_b  (data_b_dut)
    );

    wire [7:0] ref_vec = {ready_a_ref, valid_b_ref, data_b_ref};
    wire [7:0] dut_vec = {ready_a_dut, valid_b_dut, data_b_dut};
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
                    $display("Mismatch at time %0t: rst_n=%b va=%b da=%b ref=(ra=%b vb=%b db=%b) dut=(ra=%b vb=%b db=%b)",
                             $time, rst_n, valid_a, data_a,
                             ready_a_ref, valid_b_ref, data_b_ref,
                             ready_a_dut, valid_b_dut, data_b_dut);
                errors++;
            end
        end
    end

    task automatic send_word_lsb_first(input logic [5:0] w, input bit with_bubbles);
        int i;
        begin
            for (i = 0; i < 6; i++) begin
                valid_a <= 1'b1;
                data_a  <= w[i];
                @(posedge clk);
                if (with_bubbles && (i == 1 || i == 4)) begin
                    valid_a <= 1'b0;
                    data_a  <= ~w[i];
                    @(posedge clk);
                end
            end
        end
    endtask

    initial begin
        rst_n   = 1'b1;
        valid_a = 1'b1; // Present valid_a=1 even while ready_a=0 to verify handshake!
        data_a  = 1'b1;
        #1;
        rst_n = 1'b0;
        #1;
        check_en = 1'b1;

        @(posedge clk);
        @(negedge clk);
        rst_n = 1'b1;

        // First rising edge after release has ready_a==0: bit presented here MUST be ignored!
        @(posedge clk);
        // Now ready_a==1: send asymmetric words (catches LSB/MSB inversion)
        send_word_lsb_first(6'b100000, 1'b0);
        send_word_lsb_first(6'b000001, 1'b0);
        send_word_lsb_first(6'b101100, 1'b0);
        send_word_lsb_first(6'b010011, 1'b1);
        valid_a <= 1'b0;
        repeat (3) @(posedge clk);

        // Mid-word async reset (3 bits sent, then reset discards partial word!)
        valid_a <= 1'b1; data_a <= 1'b1; @(posedge clk);
        data_a <= 1'b0; @(posedge clk);
        data_a <= 1'b1; @(posedge clk);
        @(negedge clk); #1;
        rst_n = 1'b0;
        @(posedge clk);
        @(negedge clk); #1;
        rst_n = 1'b1;
        // First edge after reset release still has ready_a==0
        valid_a <= 1'b1; data_a <= 1'b1;
        @(posedge clk);
        send_word_lsb_first(6'b110101, 1'b0);

        // Randomized stress
        repeat (200) begin
            valid_a <= ($urandom_range(0, 2) != 0);
            data_a  <= $urandom_range(0, 1);
            @(posedge clk);
        end
        valid_a <= 1'b0;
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
