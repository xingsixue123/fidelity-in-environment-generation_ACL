`timescale 1ps/1ps

module tb;

    reg clk = 1'b0;
    always #5 clk = ~clk;

    reg rst_n;
    reg data;

    wire match_ref, match_dut;
    wire not_match_ref, not_match_dut;

    RefModule u_ref (
        .clk       (clk),
        .rst_n     (rst_n),
        .data      (data),
        .match     (match_ref),
        .not_match (not_match_ref)
    );

    TopModule u_dut (
        .clk       (clk),
        .rst_n     (rst_n),
        .data      (data),
        .match     (match_dut),
        .not_match (not_match_dut)
    );

    int errors = 0;
    int samples = 0;
    bit check_en = 1'b0;

    wire [1:0] ref_vec = {match_ref, not_match_ref};
    wire [1:0] dut_vec = {match_dut, not_match_dut};
    wire tb_match = (ref_vec === (ref_vec ^ dut_vec ^ ref_vec));

    always @(posedge clk or negedge clk) begin
        #1;
        if (check_en) begin
            samples++;
            if (!tb_match) begin
                if (errors < 10)
                    $display("Mismatch at time %0t: rst_n=%b data=%b | ref=(m=%b,nm=%b) dut=(m=%b,nm=%b)",
                             $time, rst_n, data, match_ref, not_match_ref, match_dut, not_match_dut);
                errors++;
            end
        end
    end

    task automatic send_bit(input reg bit_val);
        begin
            data <= bit_val;
            @(posedge clk);
        end
    endtask

    task automatic send_group(input [5:0] grp);
        integer k;
        begin
            for (k = 5; k >= 0; k = k - 1) begin
                send_bit(grp[k]);
            end
        end
    endtask

    integer i, b, seed;
    reg [31:0] rval;

    initial begin
        rst_n <= 1'b0;
        data  <= 1'b0;

        @(posedge clk);
        check_en <= 1'b1;
        @(posedge clk);
        rst_n <= 1'b1;

        // 1. Back-to-back matching groups (011100 x 3)
        send_group(6'b011100);
        send_group(6'b011100);
        send_group(6'b011100);

        // 2. Single-bit mismatch at each position 1..6 (MSB=pos1 .. LSB=pos6)
        for (b = 5; b >= 0; b = b - 1) begin
            send_group(6'b011100 ^ (6'b1 << b));
        end

        // 3. All zeros and all ones
        send_group(6'b000000);
        send_group(6'b111111);

        // 4. Boundary-crossing 011100 (must NOT match!)
        send_group(6'b111011);
        send_group(6'b100111);
        send_group(6'b101110);
        send_group(6'b001110);
        send_group(6'b011100); // aligned match right after non-matching groups

        // 5. Async reset during match == 1 pulse (at negedge clk)
        send_group(6'b011100);
        @(negedge clk);
        rst_n <= 1'b0; // must clear match immediately
        @(posedge clk);
        rst_n <= 1'b1;
        send_group(6'b011100);

        // 6. Async reset during not_match == 1 pulse (at negedge clk)
        send_group(6'b111111);
        @(negedge clk);
        rst_n <= 1'b0; // must clear not_match immediately
        @(posedge clk);
        rst_n <= 1'b1;

        // 7. Async reset mid-group (after 3 bits), including a between-edge async pulse
        send_bit(1'b0);
        send_bit(1'b1);
        send_bit(1'b1);
        @(negedge clk);
        rst_n <= 1'b0;
        #2;
        rst_n <= 1'b1; // released before next posedge clk: async reset clears state, sync-only misses it
        @(posedge clk);
        send_group(6'b011100);

        // 8. Random 100 groups (with ~25% matching groups)
        seed = 32'h369C_F123;
        for (i = 0; i < 100; i = i + 1) begin
            rval = $random(seed);
            if ((rval[1:0] == 2'b00)) begin
                send_group(6'b011100);
            end else begin
                send_group(rval[7:2]);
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
