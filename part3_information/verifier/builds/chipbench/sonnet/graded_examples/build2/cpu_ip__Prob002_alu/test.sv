`timescale 1ns/1ps
// Combinational ALU. Two vectors per clock period (inputs change 1ns after posedge and 1ns after negedge);
// compare 1ns and 2ns after each change, and at posedge+4 / posedge+9. Undefined Operation 4'b1011 is never driven/compared.
module tb;
    reg clk = 0;
    always #5 clk = ~clk;

    reg  [31:0] SrcA, SrcB;
    reg  [3:0]  Operation;
    wire [31:0] y_ref, y_dut;

    RefModule ref_i (.SrcA(SrcA), .SrcB(SrcB), .Operation(Operation), .ALUResult(y_ref));
    TopModule dut_i (.SrcA(SrcA), .SrcB(SrcB), .Operation(Operation), .ALUResult(y_dut));

    integer errors = 0, samples = 0;
    task automatic check(input integer tag);
        begin
            samples = samples + 1;
            if (y_ref !== y_dut) begin
                errors = errors + 1;
                if (errors <= 5) $display("MISMATCH t=%0t tag=%0d op=%b A=%h B=%h ref=%h dut=%h", $time, tag, Operation, SrcA, SrcB, y_ref, y_dut);
            end
        end
    endtask

    always @(posedge clk) begin
        #4 check(1);
        #5 check(2);
    end

    reg phase = 0;
    task automatic vec(input [3:0] op, input [31:0] a, input [31:0] b);
        begin
            if (!phase) begin @(posedge clk); end else begin @(negedge clk); end
            phase = ~phase;
            #1 Operation = op; SrcA = a; SrcB = b;
            #1 check(3);
            #1 check(4);
        end
    endtask

    // valid operation codes
    function automatic [3:0] opcode_of(input integer n);   // n in 0..13
        begin
            case (n)
                0: opcode_of = 4'b0000; 1: opcode_of = 4'b0001; 2: opcode_of = 4'b0010; 3: opcode_of = 4'b0011;
                4: opcode_of = 4'b0100; 5: opcode_of = 4'b0101; 6: opcode_of = 4'b0110; 7: opcode_of = 4'b0111;
                8: opcode_of = 4'b1000; 9: opcode_of = 4'b1001; 10: opcode_of = 4'b1010; 11: opcode_of = 4'b1100;
                12: opcode_of = 4'b1101; 13: opcode_of = 4'b1110; default: opcode_of = 4'b1111;
            endcase
        end
    endfunction

    localparam NC = 32;
    reg [31:0] cv [0:NC-1];
    integer i, j, n, s, r;
    reg [31:0] a, b;
    reg [3:0] op;

    function automatic [31:0] rnd_val(input integer kind);
        reg [31:0] x;
        begin
            x = $urandom;
            case (kind % 8)
                0: rnd_val = x;
                1: rnd_val = x & 32'h0000_00FF;
                2: rnd_val = x | 32'hFFFF_FF00;
                3: rnd_val = {x[31], 31'b0} | (x & 32'h3);
                4: rnd_val = 32'h7FFF_FFFF - (x & 32'h7);
                5: rnd_val = 32'h8000_0000 + (x & 32'h7);
                6: rnd_val = 32'hFFFF_FFFF - (x & 32'h7);
                default: rnd_val = x & $urandom;
            endcase
        end
    endfunction

    initial begin
        cv[0]=32'h0000_0000; cv[1]=32'h0000_0001; cv[2]=32'h0000_0002; cv[3]=32'h0000_001F; cv[4]=32'h0000_0020;
        cv[5]=32'h0000_0021; cv[6]=32'h7FFF_FFFF; cv[7]=32'h8000_0000; cv[8]=32'h8000_0001; cv[9]=32'hFFFF_FFFF;
        cv[10]=32'hFFFF_FFFE; cv[11]=32'h0000_FFFF; cv[12]=32'hFFFF_0000; cv[13]=32'h5555_5555; cv[14]=32'hAAAA_AAAA;
        cv[15]=32'h1234_5678; cv[16]=32'hDEAD_BEEF; cv[17]=32'h0000_0040; cv[18]=32'h0000_0100; cv[19]=32'h8000_0020;
        cv[20]=32'h4000_0000; cv[21]=32'hC000_0000; cv[22]=32'h0001_0000; cv[23]=32'h0000_8000; cv[24]=32'hFFFF_FFE0;
        cv[25]=32'h7FFF_FFFE; cv[26]=32'h0000_000F; cv[27]=32'h0000_0010; cv[28]=32'hFFFF_FFF0; cv[29]=32'hFFFF_8000;
        cv[30]=32'h0000_7FFF; cv[31]=32'h0F0F_0F0F;
        Operation = 0; SrcA = 0; SrcB = 0;
        @(posedge clk);

        // 1) every operation x all corner-operand pairs
        for (n = 0; n < 15; n = n + 1)
            for (i = 0; i < NC; i = i + 1)
                for (j = 0; j < NC; j = j + 1)
                    vec(opcode_of(n), cv[i], cv[j]);

        // 2) shifts: every shift amount, with upper SrcB bits clear / set / random, on several data patterns
        for (n = 4; n <= 7; n = n + 1) begin
            if (n != 6) begin
                for (i = 0; i < NC; i = i + 1)
                    for (s = 0; s < 32; s = s + 1) begin
                        op = opcode_of(n);
                        vec(op, cv[i], {27'd0, s[4:0]});
                        vec(op, cv[i], {27'h7FF_FFFF, s[4:0]});
                        vec(op, cv[i], {$urandom, 5'd0} | {27'd0, s[4:0]});
                        vec(op, cv[i], 32'h0000_0020 | {27'd0, s[4:0]});
                        vec(op, cv[i], 32'h8000_0000 | {27'd0, s[4:0]});
                    end
            end
        end

        // 3) near-equal / adjacent operands for compares, add/sub carry chains
        for (n = 0; n < 15; n = n + 1)
            for (i = 0; i < 400; i = i + 1) begin
                a = rnd_val($urandom);
                case ($urandom % 6)
                    0: b = a;
                    1: b = a + 1;
                    2: b = a - 1;
                    3: b = ~a;
                    4: b = -a;
                    default: b = rnd_val($urandom);
                endcase
                vec(opcode_of(n), a, b);
            end

        // 4) long random run (operation random each time, operands from mixed distributions)
        for (i = 0; i < 16000; i = i + 1) begin
            a = rnd_val($urandom);
            b = ($urandom % 4 == 0) ? a : rnd_val($urandom);
            vec(opcode_of($urandom % 15), a, b);
        end
        // 5) same operands, switching operation back to back
        for (i = 0; i < 300; i = i + 1) begin
            a = rnd_val($urandom); b = rnd_val($urandom);
            for (n = 0; n < 15; n = n + 1) vec(opcode_of(n), a, b);
        end
        @(posedge clk); #3;
        $finish;
    end

    final $display("Mismatches: %0d in %0d samples", errors, samples);
    initial begin #1000000000; $display("TIMEOUT"); $finish; end
endmodule
