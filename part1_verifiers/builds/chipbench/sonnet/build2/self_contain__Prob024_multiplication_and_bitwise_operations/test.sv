// Testbench: combinational multiply-by-0xFB. Exhaustive over all 256 inputs, in ascending,
// descending and pseudo-random order (so every input->input transition class is exercised).
module tb;
    reg  [7:0]  A;
    wire [15:0] B_ref, B_dut;

    integer errors  = 0;
    integer samples = 0;
    integer i, k;
    reg [7:0] v;

    RefModule good1 (.A(A), .B(B_ref));
    TopModule top_module1 (.A(A), .B(B_dut));

    task automatic check(input integer tag);
        begin
            samples = samples + 1;
            if (B_ref !== B_dut) begin
                errors = errors + 1;
                if (errors <= 10)
                    $display("MISMATCH t=%0d tag=%0d A=%h ref=%h dut=%h", $time, tag, A, B_ref, B_dut);
            end
        end
    endtask

    task automatic apply(input [7:0] a);
        begin
            A = a;
            #1 check(1);
            #3 check(2);
            #1;
        end
    endtask

    initial begin
        A = 8'h00;
        #2;
        for (i = 0; i < 256; i = i + 1) apply(i[7:0]);
        for (i = 255; i >= 0; i = i - 1) apply(i[7:0]);
        // pseudo-random order, two passes with different strides (both coprime with 256)
        v = 8'd7;
        for (i = 0; i < 256; i = i + 1) begin apply(v); v = v + 8'd37; end
        v = 8'd201;
        for (i = 0; i < 256; i = i + 1) begin apply(v); v = v + 8'd91; end
        for (k = 0; k < 500; k = k + 1) apply($urandom);
        // corner values
        apply(8'h00); apply(8'hFF); apply(8'h01); apply(8'h80); apply(8'h7F); apply(8'hFE); apply(8'h55); apply(8'hAA);
        #1 $finish;
    end

    final begin
        $display("Simulation finished at %0d", $time);
        $display("Mismatches: %0d in %0d samples", errors, samples);
    end

    initial begin
        #10000000;
        $display("TIMEOUT");
        $finish;
    end
endmodule
