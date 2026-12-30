`timescale 1ns/1ns

module tb;
    timeunit 1ns;
    timeprecision 1ns;
    integer stats_errors = 0;
    integer stats_samples = 0;
    integer stats_errors_clk = 0;
    integer stats_first_time = 0;

    bit clk_rise = 0;
    bit clk_fall = 0;
    bit strobe = 0;
    int timeout_cycles = 100000;

    initial begin
        $dumpfile("wave.vcd");
        $dumpvars(0, tb);
    end

    task automatic wait_for_end_of_timestep;
        repeat (6) begin
            strobe <= !strobe;
            @(strobe);
        end
    endtask

    task automatic note_sample;
        input logic ok;
        begin
            stats_samples = stats_samples + 1;
            if (!ok) begin
                if (stats_errors == 0) stats_first_time = $time;
                stats_errors = stats_errors + 1;
            end
        end
    endtask

    task automatic note_clk_sample;
        input logic ok;
        begin
            stats_samples = stats_samples + 1;
            if (!ok) begin
                if (stats_errors == 0) stats_first_time = $time;
                stats_errors = stats_errors + 1;
            end
        end
    endtask

    task automatic finish_check;
        begin
            $display("Simulation finished at %0t", $time);
            $display("Mismatches: %0d in %0d samples", stats_errors, stats_samples);
            $finish;
        end
    endtask

    initial begin
        #(timeout_cycles * 10);
        $display("TIMEOUT");
        $finish;
    end


    logic [6:0] Opcode;
    logic ALUSrc_ref, MemtoReg_ref, RegWrite_ref, MemRead_ref, MemWrite_ref;
    logic [1:0] ALUOp_ref, RWSel_ref; logic Branch_ref, JalrSel_ref;
    logic ALUSrc_dut, MemtoReg_dut, RegWrite_dut, MemWrite_dut, MemRead_dut;
    logic [1:0] ALUOp_dut, RWSel_dut; logic Branch_dut, JalrSel_dut;

    RefModule ref_i(.Opcode, .ALUSrc(ALUSrc_ref), .MemtoReg(MemtoReg_ref), .RegWrite(RegWrite_ref), .MemRead(MemRead_ref), .MemWrite(MemWrite_ref), .ALUOp(ALUOp_ref), .Branch(Branch_ref), .JalrSel(JalrSel_ref), .RWSel(RWSel_ref));
    TopModule dut_i(.Opcode, .ALUSrc(ALUSrc_dut), .MemtoReg(MemtoReg_dut), .RegWrite(RegWrite_dut), .MemRead(MemRead_dut), .MemWrite(MemWrite_dut), .ALUOp(ALUOp_dut), .Branch(Branch_dut), .JalrSel(JalrSel_dut), .RWSel(RWSel_dut));

    initial begin
        for (int i = 0; i < 128; i++) begin
            Opcode = i[6:0];
            #1 note_sample((ALUSrc_dut === ALUSrc_ref) && (MemtoReg_dut === MemtoReg_ref) && (RegWrite_dut === RegWrite_ref) && (MemRead_dut === MemRead_ref) && (MemWrite_dut === MemWrite_ref) && (ALUOp_dut === ALUOp_ref) && (Branch_dut === Branch_ref) && (JalrSel_dut === JalrSel_ref) && (RWSel_dut === RWSel_ref));
        end
        finish_check;
    end
endmodule
