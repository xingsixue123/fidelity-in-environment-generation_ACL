// Testbench: combinational 32-bit ALU (Operation 4'b1011 is never applied)
module tb;
    reg clk = 0;
    always #50 clk = ~clk;

    reg  [31:0] SrcA;
    reg  [31:0] SrcB;
    reg  [3:0] Operation;
    wire [31:0] ALUResult_r;
    wire [31:0] ALUResult_d;

    RefModule ref_i (.SrcA(SrcA), .SrcB(SrcB), .Operation(Operation), .ALUResult(ALUResult_r));
    TopModule dut_i (.SrcA(SrcA), .SrcB(SrcB), .Operation(Operation), .ALUResult(ALUResult_d));

    localparam W = 32;
    wire [W-1:0] rv = {ALUResult_r};
    wire [W-1:0] dv = {ALUResult_d};
    wire [W-1:0] cv = {{32{1'b1}}};

    integer errors  = 0;
    integer samples = 0;

    // bit compared when care=1 and the reference bit is not X (X in the reference matches anything); Z must match Z
    function automatic bit differs(input [W-1:0] r, input [W-1:0] d, input [W-1:0] care);
        integer i;
        begin
            differs = 0;
            for (i = 0; i < W; i = i + 1)
                if (care[i] && r[i] !== 1'bx && r[i] !== d[i]) differs = 1;
        end
    endfunction

    task automatic check;
        begin
            samples = samples + 1;
            if (differs(rv, dv, cv)) begin
                errors = errors + 1;
                if (errors <= 10)
                    $display("MISMATCH t=%0t ref=%h dut=%h care=%h Op=%b A=%h B=%h", $time, rv, dv, cv, Operation, SrcA, SrcB);
            end
        end
    endtask

    // sampling: posedge-10, posedge+20, negedge+20 (posedge at 50+100k)
    initial begin
        #40 check;
        forever begin
            #30 check;
            #50 check;
            #20 check;
        end
    end

    // synchronous inputs change 10 after posedge
    task automatic tick;
        begin
            @(posedge clk);
            #10;
        end
    endtask


    function automatic [31:0] pick;
        input integer dummy;
        reg [31:0] r;
        begin
            case ($urandom % 12)
                0: r = 32'h0;
                1: r = 32'h1;
                2: r = 32'hFFFFFFFF;
                3: r = 32'h80000000;
                4: r = 32'h7FFFFFFF;
                5: r = 32'h80000001;
                6: r = 32'h0000FFFF;
                7: r = 32'hFFFF0000;
                8: r = $urandom % 40;                 // small values (shift amounts)
                9: r = -($urandom % 40);              // small negatives
                default: r = $urandom;
            endcase
            pick = r;
        end
    endfunction
    function automatic [3:0] pickop;
        input integer dummy;
        reg [3:0] o;
        begin
            o = $urandom;
            if (o == 4'b1011) o = 4'b1010;
            pickop = o;
        end
    endfunction

    initial begin

        integer i, a, b;
        reg [31:0] va [0:11];
        SrcA = 0; SrcB = 0; Operation = 0;
        va[0] = 32'h0; va[1] = 32'h1; va[2] = 32'hFFFFFFFF; va[3] = 32'h80000000; va[4] = 32'h7FFFFFFF;
        va[5] = 32'h80000001; va[6] = 32'h12345678; va[7] = 32'hDEADBEEF; va[8] = 32'h0000001F;
        va[9] = 32'h00000020; va[10] = 32'hFFFFFFE1; va[11] = 32'h000000FF;
        // directed: every operation (except 1011) on all pairs of the corner values
        for (i = 0; i < 16; i = i + 1) begin
            if (i != 11) begin
                for (a = 0; a < 12; a = a + 1)
                    for (b = 0; b < 12; b = b + 1) begin
                        tick; Operation = i[3:0]; SrcA = va[a]; SrcB = va[b];
                    end
            end
        end
        // every shift amount (low 5 bits) with garbage in the upper bits of SrcB
        for (i = 0; i < 64; i = i + 1) begin
            tick; Operation = 4'b0100; SrcA = 32'hA5C3_96F1; SrcB = {$urandom, 5'b0} | (i % 32); SrcB[31:5] = $urandom;
            tick; Operation = 4'b0101;
            tick; Operation = 4'b0111;
            tick; SrcA = 32'h8765_4321; Operation = 4'b0111;
            tick; Operation = 4'b0101;
            tick; Operation = 4'b0100;
        end
        // equal operands / adjacent values for comparisons
        for (i = 0; i < 100; i = i + 1) begin
            tick; SrcA = pick(0); SrcB = SrcA; Operation = pickop(0);
            tick; SrcB = SrcA + 1;
            tick; SrcB = SrcA - 1;
        end
        // random
        repeat (4000) begin
            tick; SrcA = pick(0); SrcB = pick(0); Operation = pickop(0);
        end

        tick; tick; tick;
        $finish;
    end

    final begin
        $display("Mismatches: %1d in %1d samples", errors, samples);
    end

    initial begin
        #50000000;
        $display("TIMEOUT");
        $finish;
    end
endmodule
