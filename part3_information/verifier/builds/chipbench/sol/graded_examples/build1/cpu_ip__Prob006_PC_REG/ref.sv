`define Ref_RstEnable 1'b1
`define Ref_NoStop 1'b0
`define Ref_RegBus 31:0
`define Ref_InstAddrBus 31:0
`define Ref_Branch 1'b1
`define Ref_ChipDisable 1'b0
`define Ref_ChipEnable 1'b1

module RefModule(

	input	wire										clk,
	input wire										rst,

	//Information from the control module
	input wire[5:0]               stall,
	input wire                    flush,
	input wire[`Ref_RegBus]           new_pc,

	//Information from the decode stage
	input wire                    branch_flag_i,
	input wire[`Ref_RegBus]           branch_target_address_i,
	
	output reg[`Ref_InstAddrBus]			pc,
	output reg                    ce
	
);

	always @ (posedge clk) begin
		if (ce == `Ref_ChipDisable) begin
			pc <= 32'h00000000;
		end else begin
			if(flush == 1'b1) begin
				pc <= new_pc;
			end else if(stall[0] == `Ref_NoStop) begin
				if(branch_flag_i == `Ref_Branch) begin
					pc <= branch_target_address_i;
				end else begin
		  		pc = pc + 4'h4;
		  	end
			end
		end
	end

	always @ (posedge clk) begin
		if (rst == `Ref_RstEnable) begin
			ce <= `Ref_ChipDisable;
		end else begin
			ce <= `Ref_ChipEnable;
		end
	end

endmodule