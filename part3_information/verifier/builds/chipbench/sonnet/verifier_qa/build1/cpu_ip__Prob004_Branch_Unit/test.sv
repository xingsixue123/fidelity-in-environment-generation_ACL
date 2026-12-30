// Testbench: branch unit (combinational)
module tb;
    reg clk = 0;
    always #50 clk = ~clk;

    reg  [8:0] Cur_PC;
    reg  [31:0] Imm;
    reg  JalrSel;
    reg  Branch;
    reg  [31:0] AluResult;
    wire [31:0] PC_Imm_r;
    wire [31:0] PC_Imm_d;
    wire [31:0] PC_Four_r;
    wire [31:0] PC_Four_d;
    wire [31:0] BrPC_r;
    wire [31:0] BrPC_d;
    wire PcSel_r;
    wire PcSel_d;

    RefModule ref_i (.Cur_PC(Cur_PC), .Imm(Imm), .JalrSel(JalrSel), .Branch(Branch), .AluResult(AluResult), .PC_Imm(PC_Imm_r), .PC_Four(PC_Four_r), .BrPC(BrPC_r), .PcSel(PcSel_r));
    TopModule dut_i (.Cur_PC(Cur_PC), .Imm(Imm), .JalrSel(JalrSel), .Branch(Branch), .AluResult(AluResult), .PC_Imm(PC_Imm_d), .PC_Four(PC_Four_d), .BrPC(BrPC_d), .PcSel(PcSel_d));

    localparam W = 97;
    wire [W-1:0] rv = {PC_Imm_r, PC_Four_r, BrPC_r, PcSel_r};
    wire [W-1:0] dv = {PC_Imm_d, PC_Four_d, BrPC_d, PcSel_d};
    wire [W-1:0] cv = {{32{1'b1}}, {32{1'b1}}, {32{1'b1}}, {1{1'b1}}};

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
                    $display("MISMATCH t=%0t ref=%h dut=%h care=%h PC=%h Imm=%h J=%b B=%b Alu=%h", $time, rv, dv, cv, Cur_PC, Imm, JalrSel, Branch, AluResult);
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


    initial begin

        integer i, j;
        Cur_PC = 0; Imm = 0; JalrSel = 0; Branch = 0; AluResult = 0;
        // all 8 control combinations x AluResult[0] x corner PCs and immediates
        for (i = 0; i < 16; i = i + 1)
            for (j = 0; j < 6; j = j + 1) begin
                tick;
                JalrSel = i[0]; Branch = i[1]; AluResult = {$urandom, 1'b0} | i[2]; AluResult[31:1] = $urandom;
                AluResult[0] = i[2];
                case (j)
                    0: begin Cur_PC = 9'd0;   Imm = 32'd0; end
                    1: begin Cur_PC = 9'd511; Imm = 32'hFFFF_FFFF; end
                    2: begin Cur_PC = 9'd511; Imm = 32'h0000_0001; end
                    3: begin Cur_PC = 9'd256; Imm = 32'h8000_0000; end
                    4: begin Cur_PC = 9'd1;   Imm = 32'hFFFF_FFF0; end
                    5: begin Cur_PC = $urandom; Imm = $urandom; end
                endcase
            end
        // every Cur_PC value
        for (i = 0; i < 512; i = i + 1) begin
            tick; Cur_PC = i[8:0]; Imm = $urandom; Branch = $urandom; JalrSel = $urandom; AluResult = $urandom;
        end
        // random with realistic mix of small signed immediates
        repeat (3000) begin
            tick;
            Cur_PC = $urandom; JalrSel = ($urandom % 4 == 0); Branch = ($urandom % 2); AluResult = $urandom;
            case ($urandom % 3)
                0: Imm = $urandom;
                1: Imm = $signed($urandom % 2048) - 1024;
                2: Imm = {$urandom} << 1;
            endcase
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
