module tb;
    integer errors  = 0;
    integer samples = 0;

    reg  [31:0] SrcA, SrcB;
    reg  [3:0]  Operation;
    wire [31:0] r_res, d_res;

    RefModule good1 (.SrcA(SrcA), .SrcB(SrcB), .Operation(Operation), .ALUResult(r_res));
    TopModule top_module1 (.SrcA(SrcA), .SrcB(SrcB), .Operation(Operation), .ALUResult(d_res));

    task automatic check;
        begin
            if (Operation !== 4'b1011) begin   // 1011 is not defined by the prompt
                samples = samples + 1;
                if (r_res !== d_res) begin
                    errors = errors + 1;
                    if (errors <= 10)
                        $display("MISMATCH t=%0t op=%b A=%h B=%h ref=%h dut=%h", $time, Operation, SrcA, SrcB, r_res, d_res);
                end
            end
        end
    endtask

    task automatic apply(input [3:0] op, input [31:0] a, input [31:0] b);
        begin
            Operation = op; SrcA = a; SrcB = b;
            #1 check;
            #3 check;
        end
    endtask

    reg [31:0] corner [0:23];
    integer i, j, k, seed;
    reg [31:0] ra, rb;
    initial begin
        seed = 32'h0badf00d;
        corner[0]  = 32'h00000000; corner[1]  = 32'h00000001; corner[2]  = 32'hFFFFFFFF; corner[3]  = 32'h80000000;
        corner[4]  = 32'h7FFFFFFF; corner[5]  = 32'h00000002; corner[6]  = 32'h0000001F; corner[7]  = 32'h00000020;
        corner[8]  = 32'h0000003F; corner[9]  = 32'h80000001; corner[10] = 32'hFFFFFFFE; corner[11] = 32'h55555555;
        corner[12] = 32'hAAAAAAAA; corner[13] = 32'h0000FFFF; corner[14] = 32'hFFFF0000; corner[15] = 32'h12345678;
        corner[16] = 32'hDEADBEEF; corner[17] = 32'h0000001E; corner[18] = 32'h00000010; corner[19] = 32'hFFFFFFE0;
        corner[20] = 32'hFFFFFFE1; corner[21] = 32'h000000FF; corner[22] = 32'h7FFFFFFE; corner[23] = 32'h80000002;
        SrcA = 0; SrcB = 0; Operation = 0;
        #1;
        // all ops x all corner pairs
        for (k = 0; k < 16; k = k + 1)
            for (i = 0; i < 24; i = i + 1)
                for (j = 0; j < 24; j = j + 1)
                    apply(k[3:0], corner[i], corner[j]);
        // every shift amount 0..31 (and with junk in the upper bits of SrcB), for each shift op
        for (k = 0; k < 32; k = k + 1) begin
            apply(4'b0100, 32'h80000001, k);
            apply(4'b0101, 32'h80000001, k);
            apply(4'b0111, 32'h80000001, k);
            apply(4'b0111, 32'h7FFFFFF1, k);
            apply(4'b0100, 32'hCAFEF00D, {$random(seed)} & 32'hFFFFFFE0 | k);
            apply(4'b0101, 32'hCAFEF00D, {$random(seed)} & 32'hFFFFFFE0 | k);
            apply(4'b0111, 32'hCAFEF00D, {$random(seed)} & 32'hFFFFFFE0 | k);
            apply(4'b0111, 32'h8CAFEF0D, {$random(seed)} & 32'hFFFFFFE0 | k);
        end
        // random operands, all ops
        for (i = 0; i < 6000; i = i + 1) begin
            ra = $random(seed); rb = $random(seed);
            apply($random(seed), ra, rb);
        end
        // near-equal operands (comparison ops) and sign-boundary pairs
        for (i = 0; i < 1500; i = i + 1) begin
            ra = $random(seed);
            rb = ra + ($random(seed) % 3) - 1;
            apply(4'b1000 + (i % 8), ra, rb);   // 1000..1111
            ra = {$random(seed)} % 4 == 0 ? 32'h7FFFFFFF : 32'h80000000;
            rb = ra + ($random(seed) % 3) - 1;
            apply(4'b1100 + (i % 4), ra, rb);
        end
        $finish;
    end

    initial begin
        #100000000;
        $display("TIMEOUT");
        $finish;
    end

    final $display("Mismatches: %0d in %0d samples", errors, samples);
endmodule
