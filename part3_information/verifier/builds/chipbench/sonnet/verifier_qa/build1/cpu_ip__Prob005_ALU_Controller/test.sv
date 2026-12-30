// Testbench: ALU controller (combinational), exhaustive
module tb;
    reg clk = 0;
    always #50 clk = ~clk;

    reg  [1:0] ALUOp;
    reg  [6:0] Funct7;
    reg  [2:0] Funct3;
    wire [3:0] Operation_r;
    wire [3:0] Operation_d;

    RefModule ref_i (.ALUOp(ALUOp), .Funct7(Funct7), .Funct3(Funct3), .Operation(Operation_r));
    TopModule dut_i (.ALUOp(ALUOp), .Funct7(Funct7), .Funct3(Funct3), .Operation(Operation_d));

    localparam W = 4;
    wire [W-1:0] rv = {Operation_r};
    wire [W-1:0] dv = {Operation_d};
    wire [W-1:0] cv = {{4{1'b1}}};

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
                    $display("MISMATCH t=%0t ref=%h dut=%h care=%h ALUOp=%b F7=%b F3=%b", $time, rv, dv, cv, ALUOp, Funct7, Funct3);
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

        integer k, j;
        ALUOp = 0; Funct7 = 0; Funct3 = 0;
        // exhaustive: all 2^12 input combinations
        for (k = 0; k < 4096; k = k + 1) begin
            tick; {ALUOp, Funct3, Funct7} = k[11:0];
        end
        // exhaustive again in a different order, interleaved with the interesting funct7 values
        for (k = 4095; k >= 0; k = k - 1) begin
            tick; {Funct7, ALUOp, Funct3} = k[11:0];
        end
        for (k = 0; k < 200; k = k + 1) begin
            tick;
            ALUOp = $urandom; Funct3 = $urandom;
            case ($urandom % 4)
                0: Funct7 = 7'b0000000;
                1: Funct7 = 7'b0100000;
                2: Funct7 = 7'b0100000 ^ (7'b1 << ($urandom % 7));
                3: Funct7 = $urandom;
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
