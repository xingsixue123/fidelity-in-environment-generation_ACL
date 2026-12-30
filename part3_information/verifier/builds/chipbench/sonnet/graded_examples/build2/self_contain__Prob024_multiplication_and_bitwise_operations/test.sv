`timescale 1ns/1ps
// Combinational constant multiplier B = A * 0xFB: exhaustive over all 256 inputs (in several orders and as
// transitions between every pair of values), compared 1 ns after every input change and twice per clock
// period by the free-running sampling clock (clk is not connected to the designs).
module tb;
    reg clk = 0;
    always #5 clk = ~clk;          // posedges at 5,15,25,...

    reg [7:0] A;
    wire [15:0] B_ref, B_dut;

    RefModule ref_i (.A(A), .B(B_ref));
    TopModule dut_i (.A(A), .B(B_dut));

    integer errors = 0, samples = 0;
    reg started = 0;
    task automatic check(input integer tag);
        begin
            samples = samples + 1;
            if (B_ref !== B_dut) begin
                errors = errors + 1;
                if (errors <= 5) $display("MISMATCH t=%0t tag=%0d A=%0d ref B=%0d dut B=%0d (%b)",
                                          $time, tag, A, B_ref, B_dut, B_dut);
            end
        end
    endtask

    // sampling process: twice per clock period
    always @(posedge clk) if (started) begin
        #4 check(1);
        #5 check(2);
    end

    // apply a new input (never exactly on a clock edge), compare after it settled
    task automatic apply(input [7:0] v);
        begin
            if ($time % 5 == 0) #1;
            A = v;
            started = 1;
            #1 check(10);
        end
    endtask
    // hold longer: one value per clock period with several compare points
    task automatic apply_slow(input [7:0] v);
        begin
            @(posedge clk); #1;
            A = v;
            started = 1;
            #1 check(11);
            #2 check(12);
        end
    endtask

    integer i, j;
    initial begin
        A = 8'h00;
        // exhaustive, one value per clock period (several compare points each)
        for (i = 0; i < 256; i = i + 1) apply_slow(i[7:0]);
        for (i = 255; i >= 0; i = i - 1) apply_slow(i[7:0]);
        // exhaustive, fast: ascending, descending
        for (i = 0; i < 256; i = i + 1) apply(i[7:0]);
        for (i = 255; i >= 0; i = i - 1) apply(i[7:0]);
        // all ordered transitions i -> j
        for (i = 0; i < 256; i = i + 1)
            for (j = 0; j < 256; j = j + 1) begin
                apply(i[7:0]);
                apply(j[7:0]);
            end
        // single-bit transitions from every state, powers of two, corner values
        for (i = 0; i < 256; i = i + 1)
            for (j = 0; j < 8; j = j + 1) begin
                apply(i[7:0]);
                apply(i[7:0] ^ (8'b1 << j));
            end
        for (j = 0; j < 8; j = j + 1) apply_slow(8'b1 << j);
        apply_slow(8'hFF); apply_slow(8'hFE); apply_slow(8'h80); apply_slow(8'h7F); apply_slow(8'h00);
        apply_slow(8'h01); apply_slow(8'hFB); apply_slow(8'hAA); apply_slow(8'h55);
        // random
        for (i = 0; i < 5000; i = i + 1) apply($urandom);
        for (i = 0; i < 200; i = i + 1) apply_slow($urandom);
        #20;
        $finish;
    end

    final $display("Mismatches: %0d in %0d samples", errors, samples);
    initial begin #1000000000; $display("TIMEOUT"); $finish; end
endmodule
