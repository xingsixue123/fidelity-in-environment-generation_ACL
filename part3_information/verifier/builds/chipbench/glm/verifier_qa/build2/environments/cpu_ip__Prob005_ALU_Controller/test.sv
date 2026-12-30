`timescale 1ps/1ps
        module tb;
        reg clk = 0;
        always #5 clk = ~clk;
        integer stats_errors = 0;
        integer stats_samples = 0;

        reg [1:0] ALUOp = 0;
    reg [6:0] Funct7 = 0;
    reg [2:0] Funct3 = 0;
        wire [3:0] ref_Operation;
    wire [3:0] dut_Operation;

        RefModule ref_i (
            .ALUOp(ALUOp),
        .Funct7(Funct7),
        .Funct3(Funct3),
        .Operation(ref_Operation)
        );

        TopModule dut_i (
            .ALUOp(ALUOp),
        .Funct7(Funct7),
        .Funct3(Funct3),
        .Operation(dut_Operation)
        );


        task sample;
            begin
                stats_samples = stats_samples + 1;
                if (!(ref_Operation === 4'hx) && ref_Operation !== dut_Operation) stats_errors = stats_errors + 1;
            end
        endtask

        always @(posedge clk) begin #3 sample; end
        always @(negedge clk) begin #3 sample; end


initial begin
    #1;
    repeat (400) begin
        #10 begin
            ALUOp = $urandom;
            Funct7 = $urandom;
            Funct3 = $urandom;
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
