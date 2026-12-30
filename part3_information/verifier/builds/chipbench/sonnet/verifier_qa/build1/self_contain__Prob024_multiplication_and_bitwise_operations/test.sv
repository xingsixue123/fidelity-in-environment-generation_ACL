// Testbench for self_contain__Prob024_multiplication_and_bitwise_operations
module tb;
    // clock: period 100, posedge at 50+100k
    reg clk = 0;
    always #50 clk = ~clk;

    reg  [7:0] A;
    wire [15:0] B_ref, B_dut;

    RefModule ref_i (.A(A), .B(B_ref));
    TopModule dut_i (.A(A), .B(B_dut));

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
            if (differs(16, B_ref, B_dut, {256{1'b1}})) bad = 1;
            if (bad) begin
                errors = errors + 1;
                if (errors <= 10) begin
                    $display("MISMATCH t=%0t in: A=%h | B ref=%h dut=%h", $time, A, B_ref, B_dut);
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
        A = 0;
        for (k = 0; k < 256; k = k + 1) begin
            tick;
            A = k[7:0];
        end
        for (k = 255; k >= 0; k = k - 1) begin
            tick;
            A = k[7:0];
        end
        for (k = 0; k < 300; k = k + 1) begin
            tick;
            A = $urandom;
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
