`timescale 1ns/1ps
module tb;
    reg  [7:0] in_A = 8'd0, in_B = 8'd0;
    reg  [1:0] in_operation = 2'd0;
    wire [7:0] out_ref, out_dut;

    RefModule ref_i (.in_A(in_A), .in_B(in_B), .in_operation(in_operation), .out_c(out_ref));
    TopModule dut_i (.in_A(in_A), .in_B(in_B), .in_operation(in_operation), .out_c(out_dut));

    integer errors  = 0;
    integer samples = 0;
    integer seed    = 32'h5005;
    integer op, a, b, n, r;

    task chk;
        begin
            samples = samples + 1;
            if (out_dut !== out_ref) begin
                errors = errors + 1;
                if (errors <= 8)
                    $display("ERR t=%0t op=%b A=%h B=%h : out_c dut=%h ref=%h",
                             $time, in_operation, in_A, in_B, out_dut, out_ref);
            end
        end
    endtask

    // apply a vector; the provided submodules settle through delta cycles
    // (non-blocking assigns inside always @(*)), so look 1ns later
    task apply(input [1:0] o, input [7:0] x, input [7:0] y);
        begin
            in_operation = o; in_A = x; in_B = y;
            #1 chk;
            #1;
        end
    endtask

    initial begin
        // exhaustive: every operation x every A x every B
        for (op = 0; op < 4; op = op + 1)
            for (a = 0; a < 256; a = a + 1)
                for (b = 0; b < 256; b = b + 1)
                    apply(op[1:0], a[7:0], b[7:0]);
        // exhaustive over operations for each (A,B) in a different order (op changes alone)
        for (a = 0; a < 256; a = a + 1)
            for (b = 0; b < 256; b = b + 8) begin
                apply(2'd3, a[7:0], b[7:0]);
                apply(2'd0, a[7:0], b[7:0]);
                apply(2'd2, a[7:0], b[7:0]);
                apply(2'd1, a[7:0], b[7:0]);
                apply(2'd3, a[7:0], b[7:0]);
            end
        // random-order jumps (history independence), biased to corner values
        for (n = 0; n < 30000; n = n + 1) begin
            r = $random(seed);
            a = r[7:0];
            b = r[15:8];
            case (r[19:17])
                3'd0: a = 8'h00;
                3'd1: a = 8'hFF;
                3'd2: b = 8'h00;
                3'd3: b = 8'hFF;
                3'd4: b = a;
                3'd5: b = ~a;
                default: ;
            endcase
            apply(r[21:20], a[7:0], b[7:0]);
        end
        #5 $finish;
    end

    initial begin
        #1000000000;
        $display("TIMEOUT");
        $finish;
    end

    final $display("Mismatches: %0d in %0d samples", errors, samples);
endmodule
