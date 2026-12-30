// Testbench: 8-bit ALU, exhaustive over all 2^18 (op, A, B) combinations plus random-order vectors.
// The candidate defines the provided submodules (bit_8_AND, bit_8_OR, bit_8_ADDER, mux_2X1) itself.
module tb;
    reg  [7:0] in_A, in_B;
    reg  [1:0] in_operation;
    wire [7:0] out_ref, out_dut;

    integer errors  = 0;
    integer samples = 0;

    RefModule good1 (.in_A(in_A), .in_B(in_B), .in_operation(in_operation), .out_c(out_ref));
    TopModule top_module1 (.in_A(in_A), .in_B(in_B), .in_operation(in_operation), .out_c(out_dut));

    task check;
        begin
            samples = samples + 1;
            if (out_ref !== out_dut) begin
                errors = errors + 1;
                if (errors <= 10)
                    $display("MISMATCH t=%0d op=%b A=%0d B=%0d : ref=%0d dut=%b (%0d)",
                             $time, in_operation, in_A, in_B, out_ref, out_dut, out_dut);
            end
        end
    endtask

    integer i;
    reg [31:0] r;

    initial begin
        #1;
        // exhaustive, counting order
        for (i = 0; i < 262144; i = i + 1) begin
            in_operation = i[17:16];
            in_A         = i[15:8];
            in_B         = i[7:0];
            #2 check;
        end
        // random order / transitions, each held long enough for the submodules (non-blocking comb blocks) to settle twice
        for (i = 0; i < 20000; i = i + 1) begin
            r = $urandom;
            in_operation = r[17:16];
            in_A         = r[7:0];
            in_B         = r[15:8];
            #1 check;
            #2 check;
        end
        // corners
        for (i = 0; i < 4; i = i + 1) begin
            in_operation = i[1:0];
            in_A = 8'h00; in_B = 8'h00; #1 check;
            in_A = 8'hFF; in_B = 8'hFF; #1 check;
            in_A = 8'h00; in_B = 8'hFF; #1 check;
            in_A = 8'hFF; in_B = 8'h00; #1 check;
            in_A = 8'h80; in_B = 8'h80; #1 check;
            in_A = 8'h7F; in_B = 8'h01; #1 check;
        end
        #1 $finish;
    end

    final begin
        $display("Hint: errors=%0d samples=%0d", errors, samples);
        $display("Mismatches: %0d in %0d samples", errors, samples);
    end

    initial begin
        #5000000;
        $display("TIMEOUT");
        $finish;
    end
endmodule
