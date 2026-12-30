// Testbench for self_contain__Prob011_4-bit_carry_look-ahead_adder_circuit
module tb;
    // clock: period 100, posedge at 50+100k
    reg clk = 0;
    always #50 clk = ~clk;

    reg  [3:0] A_in;
    reg  [3:0] B_in;
    reg  C_1;
    wire [3:0] S_ref, S_dut;
    wire CO_ref, CO_dut;

    RefModule ref_i (.A_in(A_in), .B_in(B_in), .C_1(C_1), .S(S_ref), .CO(CO_ref));
    TopModule dut_i (.A_in(A_in), .B_in(B_in), .C_1(C_1), .S(S_dut), .CO(CO_dut));

    integer errors  = 0;
    integer samples = 0;

    // bit i is compared when care[i]=1 and the reference bit is not X (an X in the reference matches anything);
    // a Z in the reference must be matched by Z.
    function automatic bit differs(input integer n, input [255:0] r, input [255:0] d, input [255:0] c);
        integer i;
        begin
            differs = 0;
            for (i = 0; i < n; i = i + 1)
                if (c[i] && r[i] !== 1'bx && r[i] !== d[i]) differs = 1;
        end
    endfunction

    task automatic check;
        reg bad;
        begin
            samples = samples + 1;
            bad = 0;
            if (differs(4, S_ref, S_dut, {256{1'b1}})) bad = 1;
            if (differs(1, CO_ref, CO_dut, {256{1'b1}})) bad = 1;
            if (bad) begin
                errors = errors + 1;
                if (errors <= 10) begin
                    $display("MISMATCH t=%0t in: A_in=%h B_in=%h C_1=%h | S ref=%h dut=%h CO ref=%h dut=%h", $time, A_in, B_in, C_1, S_ref, S_dut, CO_ref, CO_dut);
                end
            end
        end
    endtask

    // Sampling points per clock cycle (posedge at 50+100k): 20 after posedge, 20 after negedge, 10 before posedge.
    initial begin
        #40 check;
        forever begin
            #30 check;
            #50 check;
            #20 check;
        end
    end

    // advance to the next clock edge + 10: synchronous inputs change here
    task automatic tick;
        begin
            @(posedge clk);
            #10;
        end
    endtask

    integer k;

    initial begin
        A_in = 0; B_in = 0; C_1 = 0;
        // exhaustive over all 512 input combinations, then random
        for (k = 0; k < 512; k = k + 1) begin
            tick;
            {C_1, B_in, A_in} = k[8:0];
        end
        for (k = 0; k < 300; k = k + 1) begin
            tick;
            {C_1, B_in, A_in} = $urandom;
        end
        // reverse exhaustive order (covers transitions between distant inputs)
        for (k = 511; k >= 0; k = k - 1) begin
            tick;
            {C_1, B_in, A_in} = k[8:0];
        end
        tick; tick; tick;
        $finish;
    end

    final begin
        $display("Mismatches: %1d in %1d samples", errors, samples);
    end

    // watchdog (never reached in a normal run)
    initial begin
        #50000000;
        $display("TIMEOUT");
        $finish;
    end
endmodule
