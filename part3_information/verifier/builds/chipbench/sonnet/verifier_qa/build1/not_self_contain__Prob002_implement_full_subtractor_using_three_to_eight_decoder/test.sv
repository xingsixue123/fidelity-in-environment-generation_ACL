// Testbench: full subtractor (combinational)
module tb;
    reg clk = 0;
    always #50 clk = ~clk;                 // posedge at 50+100k

    reg  A, B, Ci;
    wire D_ref, Co_ref, D_dut, Co_dut;

    RefModule ref_i (.A(A), .B(B), .Ci(Ci), .D(D_ref), .Co(Co_ref));
    TopModule dut_i (.A(A), .B(B), .Ci(Ci), .D(D_dut), .Co(Co_dut));

    localparam W = 2;
    integer errors  = 0;
    integer samples = 0;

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
            if (differs({D_ref, Co_ref}, {D_dut, Co_dut}, {W{1'b1}})) begin
                errors = errors + 1;
                if (errors <= 10)
                    $display("MISMATCH t=%0t A=%b B=%b Ci=%b ref D=%b Co=%b dut D=%b Co=%b",
                             $time, A, B, Ci, D_ref, Co_ref, D_dut, Co_dut);
            end
        end
    endtask

    initial begin
        #40 check;
        forever begin
            #30 check;
            #50 check;
            #20 check;
        end
    end

    task automatic tick;
        begin
            @(posedge clk);
            #10;
        end
    endtask

    integer i, j;
    initial begin
        A = 0; B = 0; Ci = 0;
        // every input combination in order
        for (i = 0; i < 8; i = i + 1) begin
            tick; {A, B, Ci} = i[2:0];
        end
        // every ordered transition between two combinations
        for (i = 0; i < 8; i = i + 1)
            for (j = 0; j < 8; j = j + 1) begin
                tick; {A, B, Ci} = i[2:0];
                tick; {A, B, Ci} = j[2:0];
            end
        // single-input toggles from each state
        for (i = 0; i < 8; i = i + 1) begin
            tick; {A, B, Ci} = i[2:0];
            tick; A = ~A;
            tick; B = ~B;
            tick; Ci = ~Ci;
        end
        // random
        repeat (300) begin
            tick; {A, B, Ci} = $urandom;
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
