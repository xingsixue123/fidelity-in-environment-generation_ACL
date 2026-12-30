// Testbench: 8-bit ALU (combinational)
module tb;
    reg clk = 0;
    always #50 clk = ~clk;                 // posedge at 50+100k

    reg  [7:0] in_A, in_B;
    reg  [1:0] in_operation;
    wire [7:0] out_ref, out_dut;

    RefModule ref_i (.in_A(in_A), .in_B(in_B), .in_operation(in_operation), .out_c(out_ref));
    TopModule dut_i (.in_A(in_A), .in_B(in_B), .in_operation(in_operation), .out_c(out_dut));

    localparam W = 8;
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
            if (differs(out_ref, out_dut, {W{1'b1}})) begin
                errors = errors + 1;
                if (errors <= 10)
                    $display("MISMATCH t=%0t op=%b A=%h B=%h ref=%h dut=%h", $time, in_operation, in_A, in_B, out_ref, out_dut);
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

    reg [7:0] vals [0:15];
    integer i, j, o;
    initial begin
        vals[0] = 8'h00; vals[1] = 8'h01; vals[2] = 8'h02; vals[3] = 8'h7F;
        vals[4] = 8'h80; vals[5] = 8'h81; vals[6] = 8'hFE; vals[7] = 8'hFF;
        vals[8] = 8'h55; vals[9] = 8'hAA; vals[10] = 8'h0F; vals[11] = 8'hF0;
        vals[12] = 8'h3C; vals[13] = 8'hC3; vals[14] = 8'h10; vals[15] = 8'hEF;
        in_A = 0; in_B = 0; in_operation = 0;
        // corner values, every operation
        for (o = 0; o < 4; o = o + 1)
            for (i = 0; i < 16; i = i + 1)
                for (j = 0; j < 16; j = j + 1) begin
                    tick; in_operation = o[1:0]; in_A = vals[i]; in_B = vals[j];
                end
        // each operation on a walking one / walking zero pair
        for (o = 0; o < 4; o = o + 1)
            for (i = 0; i < 8; i = i + 1) begin
                tick; in_operation = o[1:0]; in_A = 8'h01 << i; in_B = ~(8'h01 << i);
                tick; in_A = ~(8'h01 << i); in_B = 8'h01 << i;
                tick; in_A = 8'h01 << i; in_B = 8'h01 << i;
            end
        // carry chain stress
        for (o = 2; o < 4; o = o + 1)
            for (i = 0; i < 256; i = i + 1) begin
                tick; in_operation = o[1:0]; in_A = i[7:0]; in_B = 8'hFF - i[7:0];
                tick; in_A = i[7:0]; in_B = i[7:0];
                tick; in_A = i[7:0]; in_B = 8'h01;
            end
        // random
        repeat (20000) begin
            tick;
            in_operation = $urandom;
            in_A = $urandom;
            in_B = $urandom;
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
