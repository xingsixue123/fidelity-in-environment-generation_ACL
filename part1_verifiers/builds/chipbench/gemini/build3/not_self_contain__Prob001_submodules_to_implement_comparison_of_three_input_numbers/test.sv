`timescale 1ps/1ps

module tb;
    reg        clk;
    reg        rst_n;
    reg  [7:0] a;
    reg  [7:0] b;
    reg  [7:0] c;
    wire [7:0] d_ref;
    wire [7:0] d_dut;

    integer total_samples;
    integer mismatches;
    integer i;
    reg [31:0] lfsr;

    RefModule u_ref (
        .clk   (clk),
        .rst_n (rst_n),
        .a     (a),
        .b     (b),
        .c     (c),
        .d     (d_ref)
    );

    TopModule u_dut (
        .clk   (clk),
        .rst_n (rst_n),
        .a     (a),
        .b     (b),
        .c     (c),
        .d     (d_dut)
    );

    initial begin
        clk = 1'b0;
        forever #5 clk = ~clk;
    end

    initial begin
        #500000;
        $display("TIMEOUT");
        $finish;
    end

    task automatic check;
        begin
            total_samples = total_samples + 1;
            if (d_ref !== (d_ref ^ d_dut ^ d_ref)) begin
                if (mismatches < 20)
                    $display("Mismatch at %0t: rst_n=%b a=%0d b=%0d c=%0d | ref=%0d dut=%0d",
                             $time, rst_n, a, b, c, d_ref, d_dut);
                mismatches = mismatches + 1;
            end
        end
    endtask

    task automatic apply_and_step(input [7:0] va, input [7:0] vb, input [7:0] vc);
        begin
            @(negedge clk);
            a = va;
            b = vb;
            c = vc;
            @(posedge clk);
            #1;
            check();
        end
    endtask

    function [31:0] next_lfsr(input [31:0] s);
        begin
            next_lfsr = {s[30:0], s[31] ^ s[21] ^ s[1] ^ s[0]};
        end
    endfunction

    initial begin
        total_samples = 0;
        mismatches    = 0;
        lfsr          = 32'h1ACE_B00C;

        rst_n = 1'b0;
        a     = 8'd200;
        b     = 8'd150;
        c     = 8'd100;

        // Check async reset immediately before first clock edge
        #1;
        check();

        // Hold reset across 2 rising edges
        repeat (2) begin
            @(posedge clk);
            #1;
            check();
        end

        // Release reset at negedge clk; verify 2-cycle latency:
        // 1st posedge after release -> d stays 0
        // 2nd posedge after release -> d takes min(100, 50, 75) = 50 (NOT new c=5!)
        @(negedge clk);
        rst_n = 1'b1;
        a     = 8'd100;
        b     = 8'd50;
        c     = 8'd75;
        @(posedge clk);
        #1;
        check();

        apply_and_step(8'd200, 8'd180, 8'd5);
        apply_and_step(8'd90,  8'd95,  8'd250);

        // All 6 strict orderings with varying c to detect unpipelined c
        apply_and_step(8'd10, 8'd20, 8'd30);
        apply_and_step(8'd10, 8'd30, 8'd20);
        apply_and_step(8'd20, 8'd10, 8'd30);
        apply_and_step(8'd20, 8'd30, 8'd10);
        apply_and_step(8'd30, 8'd10, 8'd20);
        apply_and_step(8'd30, 8'd20, 8'd10);

        // Tie cases
        apply_and_step(8'd40, 8'd40, 8'd90);
        apply_and_step(8'd40, 8'd90, 8'd40);
        apply_and_step(8'd90, 8'd40, 8'd40);
        apply_and_step(8'd40, 8'd40, 8'd40);
        apply_and_step(8'd15, 8'd80, 8'd80);
        apply_and_step(8'd80, 8'd15, 8'd80);
        apply_and_step(8'd80, 8'd80, 8'd15);

        // Unsigned boundary comparisons (signed vs unsigned check)
        apply_and_step(8'd127, 8'd128, 8'd255);
        apply_and_step(8'd128, 8'd127, 8'd255);
        apply_and_step(8'd255, 8'd128, 8'd127);
        apply_and_step(8'd128, 8'd255, 8'd200);
        apply_and_step(8'd200, 8'd128, 8'd255);
        apply_and_step(8'd0,   8'd128, 8'd255);
        apply_and_step(8'd255, 8'd254, 8'd253);
        apply_and_step(8'd1,   8'd128, 8'd129);
        apply_and_step(8'd220, 8'd210, 8'd230);
        apply_and_step(8'd240, 8'd245, 8'd250);

        // Mid-cycle async reset check while d is non-zero
        @(negedge clk);
        rst_n = 1'b0;
        #1;
        check(); // Must be 0 immediately before next posedge clk
        @(posedge clk);
        #1;
        check();

        // Release reset and verify 2-cycle latency again
        @(negedge clk);
        rst_n = 1'b1;
        a     = 8'd180;
        b     = 8'd190;
        c     = 8'd170;
        @(posedge clk);
        #1;
        check(); // Still 0 on 1st posedge after release
        apply_and_step(8'd60, 8'd70, 8'd80); // d becomes 170
        apply_and_step(8'd90, 8'd80, 8'd70); // d becomes 60

        // Randomized stress test with occasional async resets
        for (i = 0; i < 300; i = i + 1) begin
            lfsr = next_lfsr(lfsr);
            if (i == 100 || i == 220) begin
                @(negedge clk);
                rst_n = 1'b0;
                a     = lfsr[7:0];
                b     = lfsr[15:8];
                c     = lfsr[23:16];
                #1;
                check();
                @(posedge clk);
                #1;
                check();
                @(negedge clk);
                rst_n = 1'b1;
                a     = lfsr[23:16];
                b     = lfsr[7:0];
                c     = lfsr[15:8];
                @(posedge clk);
                #1;
                check();
            end else begin
                apply_and_step(lfsr[7:0], lfsr[15:8], lfsr[23:16]);
            end
        end

        // Flush final pipeline values
        apply_and_step(8'd0, 8'd0, 8'd0);
        apply_and_step(8'd0, 8'd0, 8'd0);

        $finish;
    end

    final begin
        $display("Mismatches: %0d in %0d samples", mismatches, total_samples);
    end
endmodule
