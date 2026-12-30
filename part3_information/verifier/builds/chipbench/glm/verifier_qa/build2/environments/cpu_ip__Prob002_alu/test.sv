`timescale 1ps/1ps
        module tb;
        reg clk = 0;
        always #5 clk = ~clk;
        integer stats_errors = 0;
        integer stats_samples = 0;

        reg [31:0] SrcA = 0;
    reg [31:0] SrcB = 0;
    reg [3:0] Operation = 0;
        wire [31:0] ref_ALUResult;
    wire [31:0] dut_ALUResult;

        RefModule ref_i (
            .SrcA(SrcA),
        .SrcB(SrcB),
        .Operation(Operation),
        .ALUResult(ref_ALUResult)
        );

        TopModule dut_i (
            .SrcA(SrcA),
        .SrcB(SrcB),
        .Operation(Operation),
        .ALUResult(dut_ALUResult)
        );


        task sample;
            begin
                stats_samples = stats_samples + 1;
                if (!(ref_ALUResult === 32'hx) && ref_ALUResult !== dut_ALUResult) stats_errors = stats_errors + 1;
            end
        endtask

        always @(posedge clk) begin #3 sample; end
        always @(negedge clk) begin #3 sample; end


initial begin
    #1;
    repeat (400) begin
        #10 begin
            SrcA = $urandom;
            SrcB = $urandom;
            Operation = $urandom;
        end
    end
    $finish;
end


        initial begin
            #2000000;
            $display("TIMEOUT");
            $finish;
        end

        final $display("Mismatches: %0d in %0d samples", stats_errors, stats_samples);
        endmodule
