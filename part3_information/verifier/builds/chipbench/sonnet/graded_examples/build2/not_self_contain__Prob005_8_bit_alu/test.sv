`timescale 1ns/1ps
// Combinational 8-bit ALU: exhaustive over in_operation x in_A x in_B (262144 combos), compared 1 ns after every
// input change, plus directed corner cases and twice per clock period by the free-running sampling clock
// (clk is not connected to the designs).
module tb;
    reg clk = 0;
    always #5 clk = ~clk;          // posedges at 5,15,25,...

    reg [7:0] in_A, in_B;
    reg [1:0] in_operation;
    wire [7:0] c_ref, c_dut;

    RefModule ref_i (.in_A(in_A), .in_B(in_B), .in_operation(in_operation), .out_c(c_ref));
    TopModule dut_i (.in_A(in_A), .in_B(in_B), .in_operation(in_operation), .out_c(c_dut));

    integer errors = 0, samples = 0;
    reg started = 0;
    task automatic check(input integer tag);
        begin
            samples = samples + 1;
            if (c_ref !== c_dut) begin
                errors = errors + 1;
                if (errors <= 5) $display("MISMATCH t=%0t tag=%0d A=%h B=%h op=%b ref=%h dut=%h",
                                          $time, tag, in_A, in_B, in_operation, c_ref, c_dut);
            end
        end
    endtask

    // sampling process: twice per clock period
    always @(posedge clk) if (started) begin
        #4 check(1);
        #5 check(2);
    end

    // apply new inputs (never exactly on a clock edge), compare after they settled
    task automatic apply(input [1:0] op, input [7:0] a, input [7:0] b);
        begin
            if ($time % 5 == 0) #1;
            in_operation = op; in_A = a; in_B = b;
            started = 1;
            #1 check(10);
        end
    endtask
    // hold longer: one combination per clock period with several compare points
    task automatic apply_slow(input [1:0] op, input [7:0] a, input [7:0] b);
        begin
            @(posedge clk); #1;
            in_operation = op; in_A = a; in_B = b;
            started = 1;
            #1 check(11);
            #2 check(12);
        end
    endtask

    integer i, j, k;
    reg [7:0] corner [0:11];
    initial begin
        in_A = 0; in_B = 0; in_operation = 0;
        corner[0] = 8'h00; corner[1] = 8'h01; corner[2] = 8'h02; corner[3] = 8'h7F;
        corner[4] = 8'h80; corner[5] = 8'h81; corner[6] = 8'hFE; corner[7] = 8'hFF;
        corner[8] = 8'hAA; corner[9] = 8'h55; corner[10] = 8'h0F; corner[11] = 8'hF0;
        // directed: corner values, every opcode, slowly (clock sampler sees them)
        for (k = 0; k < 4; k = k + 1)
            for (i = 0; i < 12; i = i + 1)
                for (j = 0; j < 12; j = j + 1)
                    apply_slow(k[1:0], corner[i], corner[j]);
        // examples from the prompt text
        apply_slow(2'b00, 8'b10101100, 8'b00111010);
        apply_slow(2'b01, 8'b10101100, 8'b00111010);
        apply_slow(2'b10, 8'b10101100, 8'b00111010);
        apply_slow(2'b11, 8'b10101100, 8'b00111010);
        // opcode sweep with fixed operands (opcode changes only)
        for (i = 0; i < 256; i = i + 1) begin
            apply(2'b00, i[7:0], ~i[7:0]); apply(2'b01, i[7:0], ~i[7:0]);
            apply(2'b10, i[7:0], ~i[7:0]); apply(2'b11, i[7:0], ~i[7:0]);
            apply(2'b10, i[7:0], ~i[7:0]); apply(2'b01, i[7:0], ~i[7:0]); apply(2'b00, i[7:0], ~i[7:0]);
            apply(2'b11, i[7:0], ~i[7:0]); apply(2'b00, i[7:0], ~i[7:0]); apply(2'b11, i[7:0], ~i[7:0]);
        end
        // exhaustive: all opcodes x all A x all B
        for (k = 0; k < 4; k = k + 1)
            for (i = 0; i < 256; i = i + 1)
                for (j = 0; j < 256; j = j + 1)
                    apply(k[1:0], i[7:0], j[7:0]);
        // exhaustive in a different order (opcode fastest, B, A): many opcode switches with other operand values
        for (i = 255; i >= 0; i = i - 1)
            for (j = 255; j >= 0; j = j - 1)
                for (k = 3; k >= 0; k = k - 1)
                    if (((i * 7 + j * 13 + k) % 23) == 0) apply(k[1:0], i[7:0], j[7:0]);
        // single-bit flips of every input bit from random states (18 input bits)
        for (i = 0; i < 1500; i = i + 1) begin
            k = $urandom;
            apply(k[17:16], k[15:8], k[7:0]);
            for (j = 0; j < 18; j = j + 1) begin
                k = k ^ (1 << j);
                apply(k[17:16], k[15:8], k[7:0]);
            end
        end
        // random, slower, with the clock sampler observing them
        for (i = 0; i < 500; i = i + 1) begin
            k = $urandom;
            apply_slow(k[17:16], k[15:8], k[7:0]);
        end
        #20;
        $finish;
    end

    final $display("Mismatches: %0d in %0d samples", errors, samples);
    initial begin #1000000000; $display("TIMEOUT"); $finish; end
endmodule
