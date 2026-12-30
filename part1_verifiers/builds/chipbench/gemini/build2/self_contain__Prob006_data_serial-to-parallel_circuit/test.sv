`timescale 1 ps/1 ps

module tb();

    typedef struct packed {
        int errors;
        int errortime;
        int clocks;
    } stats;

    stats stats1;

    reg clk = 0;
    initial forever #5 clk = ~clk;

    logic rst_n, valid_a, data_a;
    wire  ready_a_ref, valid_b_ref;
    wire [5:0] data_b_ref;
    wire  ready_a_dut, valid_b_dut;
    wire [5:0] data_b_dut;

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

    task automatic send_word6(input [5:0] w, input int gap);
        int k, g;
        begin
            for (k = 0; k < 6; k = k + 1) begin
                @(posedge clk);
                valid_a <= 1'b1;
                data_a  <= w[k]; // LSB first
                for (g = 0; g < gap; g = g + 1) begin
                    @(posedge clk);
                    valid_a <= 1'b0;
                    data_a  <= ~w[k];
                end
            end
        end
    endtask

    integer seed;

    initial begin
        seed = 32'h0606_1234;
        rst_n = 1'b0; valid_a = 1'b1; data_a = 1'b1;

        repeat (2) @(posedge clk);
        // Release reset while valid_a=1, data_a=1: first edge has ready_a==0 so bit must be IGNORED!
        rst_n <= 1'b1;
        @(posedge clk); // ready_a rises here; this bit was presented while ready_a==0

        // Send asymmetric words back-to-back (no bubbles) to test LSB-first ordering & zero-bubble streaming
        send_word6(6'b100000, 0);
        send_word6(6'b000001, 0);
        send_word6(6'b101100, 0);
        send_word6(6'b010011, 0);
        send_word6(6'b111111, 0);
        send_word6(6'b000000, 0);

        // Idle gap after word to verify valid_b drops to 0 and data_b holds
        @(posedge clk); valid_a <= 1'b0; data_a <= 1'b1;
        repeat (4) @(posedge clk);

        // Words with valid_a=0 bubbles between bits
        send_word6(6'b110101, 1);
        send_word6(6'b001010, 2);
        @(posedge clk); valid_a <= 1'b0;
        repeat (3) @(posedge clk);

        // Mid-word asynchronous reset (send 3 bits then reset at negedge)
        @(posedge clk); valid_a <= 1'b1; data_a <= 1'b1;
        @(posedge clk); valid_a <= 1'b1; data_a <= 1'b0;
        @(posedge clk); valid_a <= 1'b1; data_a <= 1'b1;
        @(negedge clk);
        rst_n <= 1'b0;
        @(posedge clk);
        rst_n <= 1'b1;
        @(posedge clk); // ready_a rises here; bit ignored
        send_word6(6'b101010, 0);

        // Randomized stress
        repeat (300) begin
            @(posedge clk);
            valid_a <= (($unsigned($random(seed)) % 3) != 0);
            data_a  <= $random(seed);
        end

        @(posedge clk); valid_a <= 1'b0;
        repeat (3) @(posedge clk);
        @(negedge clk);
        #2 $finish;
    end

    always @(posedge clk, negedge clk) begin
        #1;
        stats1.clocks++;
        if (!tb_match) begin
            if (stats1.errors == 0) stats1.errortime = $time;
            stats1.errors++;
        end
    end

    final begin
        $display("Simulation finished at %0d ps", $time);
        $display("Mismatches: %0d in %0d samples", stats1.errors, stats1.clocks);
    end

    initial begin
        #1000000
        $display("TIMEOUT");
        $finish();
    end

endmodule
