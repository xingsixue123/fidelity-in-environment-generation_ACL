`timescale 1ns/1ps
module tb;
    reg  [7:0]  A = 8'd0;
    wire [15:0] B_ref, B_dut;

    RefModule ref_i (.A(A), .B(B_ref));
    TopModule dut_i (.A(A), .B(B_dut));

    integer errors  = 0;
    integer samples = 0;
    integer seed    = 32'h5eed0024;

    task chk;
        begin
            samples = samples + 1;
            if (B_dut !== B_ref) begin
                errors = errors + 1;
                if (errors <= 10)
                    $display("MISMATCH t=%0t A=%0d (0x%h) B dut=%h ref=%h", $time, A, A, B_dut, B_ref);
            end
        end
    endtask

    // apply a value, check shortly after and a bit later (pure combinational: no clock involved)
    task apply(input [7:0] v);
        begin
            A = v;
            #1 chk;
            #2 chk;
        end
    endtask

    integer a, b, i, k;
    reg [7:0] rv;

    initial begin
        #1;
        // every value from the all-zero state and from the all-one state
        for (a = 0; a < 256; a = a + 1) begin
            apply(8'h00); apply(a[7:0]);
        end
        for (a = 0; a < 256; a = a + 1) begin
            apply(8'hFF); apply(a[7:0]);
        end
        // every ordered pair of consecutive values
        for (a = 0; a < 256; a = a + 1)
            for (b = 0; b < 256; b = b + 1) begin
                A = a[7:0]; #1 chk;
                A = b[7:0]; #1 chk;
            end
        // single-bit walks, descending, ascending
        for (k = 0; k < 8; k = k + 1) begin apply(8'h01 << k); apply(~(8'h01 << k)); end
        for (a = 255; a >= 0; a = a - 1) apply(a[7:0]);
        for (a = 0; a < 256; a = a + 1) apply(a[7:0]);
        // random
        for (i = 0; i < 5000; i = i + 1) begin
            rv = $random(seed);
            apply(rv);
        end
        #5;
        $finish;
    end

    initial begin
        #200000000;
        $display("TIMEOUT");
        $finish;
    end

    final begin
        $display("Mismatches: %0d in %0d samples", errors, samples);
    end
endmodule
