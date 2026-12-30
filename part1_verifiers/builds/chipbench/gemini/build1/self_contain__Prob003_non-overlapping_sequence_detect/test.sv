`timescale 1 ps/1 ps

module tb();
    logic clk = 0;
    logic rst_n, data;
    logic match_ref, not_match_ref;
    logic match_dut, not_match_dut;

    always #5 clk = ~clk;

    RefModule good1 (
        .clk       (clk),
        .rst_n     (rst_n),
        .data      (data),
        .match     (match_ref),
        .not_match (not_match_ref)
    );

    TopModule top_module1 (
        .clk       (clk),
        .rst_n     (rst_n),
        .data      (data),
        .match     (match_dut),
        .not_match (not_match_dut)
    );

    wire [1:0] ref_vec = {match_ref, not_match_ref};
    wire [1:0] dut_vec = {match_dut, not_match_dut};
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
                    $display("Mismatch at time %0t: rst_n=%b data=%b ref=(m=%b nm=%b) dut=(m=%b nm=%b)",
                             $time, rst_n, data, match_ref, not_match_ref, match_dut, not_match_dut);
                errors++;
            end
        end
    end

    task automatic send_group(input logic [5:0] grp);
        int i;
        begin
            for (i = 5; i >= 0; i--) begin
                data <= grp[i];
                @(posedge clk);
            end
        end
    endtask

    initial begin
        int k;
        rst_n = 1'b1;
        data  = 1'b0;
        #1;
        rst_n = 1'b0;
        #1;
        check_en = 1'b1;

        @(posedge clk);
        @(negedge clk);
        rst_n = 1'b1;

        // Back-to-back matching groups 011100
        send_group(6'b011100);
        send_group(6'b011100);

        // Shifted pattern spanning group boundary: 000_011 | 100_000 (neither matches!)
        send_group(6'b000011);
        send_group(6'b100000);

        // Diverging at each bit position (0..5), each followed by a valid match
        send_group(6'b111100); send_group(6'b011100);
        send_group(6'b001100); send_group(6'b011100);
        send_group(6'b010100); send_group(6'b011100);
        send_group(6'b011000); send_group(6'b011100);
        send_group(6'b011110); send_group(6'b011100);
        send_group(6'b011101); send_group(6'b011100);

        // All 64 possible 6-bit groups
        for (k = 0; k < 64; k++) begin
            send_group(k[5:0]);
        end

        // Async reset during MATCH pulse (must immediately clear match=0, not_match=0)
        send_group(6'b011100);
        @(negedge clk); #1;
        rst_n = 1'b0;
        @(posedge clk);
        @(negedge clk); #1;
        rst_n = 1'b1;

        // Async reset during NOT_MATCH pulse
        send_group(6'b111111);
        @(negedge clk); #1;
        rst_n = 1'b0;
        @(posedge clk);
        @(negedge clk); #1;
        rst_n = 1'b1;

        // Verify alignment restarts cleanly from bit 0 after reset
        send_group(6'b011100);
        @(posedge clk);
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
