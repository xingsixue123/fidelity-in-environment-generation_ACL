`timescale 1ps/1ps

module tb;
    reg  [7:0] in_A;
    reg  [7:0] in_B;
    reg  [1:0] in_operation;
    wire [7:0] out_c_ref;
    wire [7:0] out_c_dut;

    integer total_samples;
    integer mismatches;
    integer i;
    integer j;
    integer op;
    reg [31:0] lfsr;
    reg [7:0]  corners [0:9];

    RefModule u_ref (
        .in_A         (in_A),
        .in_B         (in_B),
        .in_operation (in_operation),
        .out_c        (out_c_ref)
    );

    TopModule u_dut (
        .in_A         (in_A),
        .in_B         (in_B),
        .in_operation (in_operation),
        .out_c        (out_c_dut)
    );

    initial begin
        #500000;
        $display("TIMEOUT");
        $finish;
    end

    task automatic check;
        begin
            total_samples = total_samples + 1;
            if (out_c_ref !== (out_c_ref ^ out_c_dut ^ out_c_ref)) begin
                if (mismatches < 25)
                    $display("Mismatch at %0t: A=%h B=%h op=%b | ref=%h dut=%h",
                             $time, in_A, in_B, in_operation, out_c_ref, out_c_dut);
                mismatches = mismatches + 1;
            end
        end
    endtask

    task automatic apply(input [7:0] va, input [7:0] vb, input [1:0] vop);
        begin
            in_A         = va;
            in_B         = vb;
            in_operation = vop;
            #5;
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
        lfsr          = 32'h8BAD_F00D;

        corners[0] = 8'h00;
        corners[1] = 8'h01;
        corners[2] = 8'h0F;
        corners[3] = 8'h55;
        corners[4] = 8'h7F;
        corners[5] = 8'h80;
        corners[6] = 8'hAA;
        corners[7] = 8'hF0;
        corners[8] = 8'hFE;
        corners[9] = 8'hFF;

        // Exhaustive corner matrix across all 4 operations
        for (op = 0; op < 4; op = op + 1) begin
            for (i = 0; i < 10; i = i + 1) begin
                for (j = 0; j < 10; j = j + 1) begin
                    apply(corners[i], corners[j], op[1:0]);
                end
            end
        end

        // Single-input transitions (operation toggle, B toggle, A toggle)
        apply(8'h3C, 8'h25, 2'b00);
        apply(8'h3C, 8'h25, 2'b01);
        apply(8'h3C, 8'h25, 2'b10);
        apply(8'h3C, 8'h25, 2'b11);
        apply(8'h3C, 8'h25, 2'b10);
        apply(8'h3C, 8'h91, 2'b10);
        apply(8'h3C, 8'h91, 2'b11);
        apply(8'hC4, 8'h91, 2'b11);
        apply(8'hC4, 8'h91, 2'b01);
        apply(8'hC4, 8'h91, 2'b00);

        // Randomized stress test
        for (i = 0; i < 500; i = i + 1) begin
            lfsr = next_lfsr(lfsr);
            apply(lfsr[7:0], lfsr[15:8], lfsr[17:16]);
        end

        $finish;
    end

    final begin
        $display("Mismatches: %0d in %0d samples", mismatches, total_samples);
    end
endmodule
