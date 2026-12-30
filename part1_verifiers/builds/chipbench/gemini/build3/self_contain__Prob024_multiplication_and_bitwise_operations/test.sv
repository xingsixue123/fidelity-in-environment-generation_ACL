`timescale 1ps/1ps

module tb;

    logic [7:0]  A;
    wire  [15:0] B_ref, B_dut;

    RefModule good1 (
        .A (A),
        .B (B_ref)
    );

    TopModule top_module1 (
        .A (A),
        .B (B_dut)
    );

    int errors = 0;
    int samples = 0;

    wire tb_match = (B_ref === (B_ref ^ B_dut ^ B_ref));

    task automatic check_val(input logic [7:0] val);
        begin
            A = val;
            #10;
            samples++;
            if (!tb_match) begin
                if (errors < 10)
                    $display("Mismatch at time %0t: A=%0d (0x%02h) | ref=%0d (0x%04h) dut=%0d (0x%04h)",
                             $time, A, A, B_ref, B_ref, B_dut, B_dut);
                errors++;
            end
        end
    endtask

    integer i;

    initial begin
        // Exhaustively test all 256 values 0..255
        for (i = 0; i < 256; i = i + 1) begin
            check_val(i[7:0]);
        end

        // Additional boundary transitions
        check_val(8'h00);
        check_val(8'hFF);
        check_val(8'h01);
        check_val(8'hFE);
        check_val(8'h80);
        check_val(8'h7F);
        check_val(8'hAA);
        check_val(8'h55);

        $finish;
    end

    final begin
        $display("Mismatches: %0d in %0d samples", errors, samples);
    end

    initial begin
        #1000000;
        $display("TIMEOUT");
        $finish;
    end

endmodule
