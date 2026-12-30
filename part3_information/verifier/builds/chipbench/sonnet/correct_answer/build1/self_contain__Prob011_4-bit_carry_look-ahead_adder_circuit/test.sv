`timescale 1ns/1ps
// Testbench: purely combinational 4-bit adder with carry-in. All 2^9 input combinations are
// applied in several different orders (ascending, descending, pseudo-random permutation,
// return-to-zero) and compared with RefModule shortly after the change and again just
// before the next change.
module tb;
    reg  [3:0] A_in;
    reg  [3:0] B_in;
    reg        C_1;
    wire [3:0] r_S, d_S;
    wire       r_CO, d_CO;

    RefModule ref_i (.A_in(A_in), .B_in(B_in), .C_1(C_1), .S(r_S), .CO(r_CO));
    TopModule dut   (.A_in(A_in), .B_in(B_in), .C_1(C_1), .S(d_S), .CO(d_CO));

    integer errors = 0;
    integer nsamp  = 0;

    task sample;
        begin
            nsamp = nsamp + 1;
            if (r_S !== d_S || r_CO !== d_CO) begin
                errors = errors + 1;
                if (errors <= 8)
                    $display("ERR t=%0d A=%h B=%h C=%b ref S=%h CO=%b | dut S=%h CO=%b", $time,
                             A_in, B_in, C_1, r_S, r_CO, d_S, d_CO);
            end
        end
    endtask

    task apply(input [8:0] v);
        begin
            {C_1, B_in, A_in} = v;
            #1 sample;
            #3 sample;
            #1;
        end
    endtask

    integer i, idx;
    initial begin
        A_in = 4'd0; B_in = 4'd0; C_1 = 1'b0;
        #5;
        for (i = 0; i < 512; i = i + 1) apply(i[8:0]);
        for (i = 511; i >= 0; i = i - 1) apply(i[8:0]);
        idx = 7;
        for (i = 0; i < 512; i = i + 1) begin
            apply(idx[8:0]);
            idx = (idx * 5 + 3) % 512;
        end
        for (i = 0; i < 512; i = i + 1) begin
            apply(9'd0);
            apply(i[8:0]);
        end
        for (i = 0; i < 512; i = i + 1) begin
            apply(~i[8:0]);
            apply(i[8:0]);
        end
        // hold the same input for a while (no hidden state / glitch)
        apply(9'h1ff); #20 sample;
        apply(9'h0aa); #20 sample;
        $finish;
    end

    initial begin
        #10000000;
        $display("TIMEOUT");
        $finish;
    end

    final $display("Mismatches: %0d in %0d samples", errors, nsamp);
endmodule
