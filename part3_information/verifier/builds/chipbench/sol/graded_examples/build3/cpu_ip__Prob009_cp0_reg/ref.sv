`define Ref_RstEnable 1'b1
`define Ref_ZeroWord 32'h00000000
`define Ref_WriteEnable 1'b1
`define Ref_InDelaySlot 1'b1
`define Ref_InterruptAssert 1'b1
`define Ref_InterruptNotAssert 1'b0
`define Ref_RegBus 31:0
`define Ref_CP0_REG_COUNT    5'b01001        //Read-write
`define Ref_CP0_REG_COMPARE    5'b01011      //Read-write
`define Ref_CP0_REG_STATUS    5'b01100       //Read-write
`define Ref_CP0_REG_CAUSE    5'b01101        //Read-only
`define Ref_CP0_REG_EPC    5'b01110          //Read-write
`define Ref_CP0_REG_PrId    5'b01111         //Read-only
`define Ref_CP0_REG_CONFIG    5'b10000       //Read-only
module RefModule(

	input	wire										clk,
	input wire										rst,
	
	
	input wire                    we_i,
	input wire[4:0]               waddr_i,
	input wire[4:0]               raddr_i,
	input wire[`Ref_RegBus]           data_i,
	
	input wire[31:0]              excepttype_i,
	input wire[5:0]               int_i,
	input wire[`Ref_RegBus]           current_inst_addr_i,
	input wire                    is_in_delayslot_i,
	
	output reg[`Ref_RegBus]           data_o,
	output reg[`Ref_RegBus]           count_o,
	output reg[`Ref_RegBus]           compare_o,
	output reg[`Ref_RegBus]           status_o,
	output reg[`Ref_RegBus]           cause_o,
	output reg[`Ref_RegBus]           epc_o,
	output reg[`Ref_RegBus]           config_o,
	output reg[`Ref_RegBus]           prid_o,
	
	output reg                   timer_int_o    
	
);

	always @ (posedge clk) begin
		if(rst == `Ref_RstEnable) begin
			count_o <= `Ref_ZeroWord;
			compare_o <= `Ref_ZeroWord;
			//status register: CU is 0001, indicating coprocessor CP0 is available
			status_o <= 32'b00010000000000000000000000000000;
			cause_o <= `Ref_ZeroWord;
			epc_o <= `Ref_ZeroWord;
			//config register: BE is 1, indicating Big-Endian; MT is 00, indicating no MMU
			config_o <= 32'b00000000000000001000000000000000;
			//Processor ID: company L corresponds to 0x48, processor number 0x1, processor type, version 1.0
			prid_o <= 32'b00000000010011000000000100000010;
      timer_int_o <= `Ref_InterruptNotAssert;
		end else begin
		  count_o <= count_o + 1 ;
		  cause_o[15:10] <= int_i;
		
			if(compare_o != `Ref_ZeroWord && count_o == compare_o) begin
				timer_int_o <= `Ref_InterruptAssert;
			end
					
			if(we_i == `Ref_WriteEnable) begin
				case (waddr_i) 
					`Ref_CP0_REG_COUNT:		begin
						count_o <= data_i;
					end
					`Ref_CP0_REG_COMPARE:	begin
						compare_o <= data_i;
						//count_o <= `Ref_ZeroWord;
            timer_int_o <= `Ref_InterruptNotAssert;
					end
					`Ref_CP0_REG_STATUS:	begin
						status_o <= data_i;
					end
					`Ref_CP0_REG_EPC:	begin
						epc_o <= data_i;
					end
					`Ref_CP0_REG_CAUSE:	begin
					  //cause register: only IP[1:0], IV, and WP fields are writable
						cause_o[9:8] <= data_i[9:8];
						cause_o[23] <= data_i[23];
						cause_o[22] <= data_i[22];
					end					
				endcase  //case addr_i
			end

			case (excepttype_i)
				32'h00000001:		begin
					if(is_in_delayslot_i == `Ref_InDelaySlot ) begin
						epc_o <= current_inst_addr_i - 4 ;
						cause_o[31] <= 1'b1;
					end else begin
					  epc_o <= current_inst_addr_i;
					  cause_o[31] <= 1'b0;
					end
					status_o[1] <= 1'b1;
					cause_o[6:2] <= 5'b00000;
					
				end
				32'h00000008:		begin
					if(status_o[1] == 1'b0) begin
						if(is_in_delayslot_i == `Ref_InDelaySlot ) begin
							epc_o <= current_inst_addr_i - 4 ;
							cause_o[31] <= 1'b1;
						end else begin
					  	epc_o <= current_inst_addr_i;
					  	cause_o[31] <= 1'b0;
						end
					end
					status_o[1] <= 1'b1;
					cause_o[6:2] <= 5'b01000;			
				end
				32'h0000000a:		begin
					if(status_o[1] == 1'b0) begin
						if(is_in_delayslot_i == `Ref_InDelaySlot ) begin
							epc_o <= current_inst_addr_i - 4 ;
							cause_o[31] <= 1'b1;
						end else begin
					  	epc_o <= current_inst_addr_i;
					  	cause_o[31] <= 1'b0;
						end
					end
					status_o[1] <= 1'b1;
					cause_o[6:2] <= 5'b01010;					
				end
				32'h0000000d:		begin
					if(status_o[1] == 1'b0) begin
						if(is_in_delayslot_i == `Ref_InDelaySlot ) begin
							epc_o <= current_inst_addr_i - 4 ;
							cause_o[31] <= 1'b1;
						end else begin
					  	epc_o <= current_inst_addr_i;
					  	cause_o[31] <= 1'b0;
						end
					end
					status_o[1] <= 1'b1;
					cause_o[6:2] <= 5'b01101;					
				end
				32'h0000000c:		begin
					if(status_o[1] == 1'b0) begin
						if(is_in_delayslot_i == `Ref_InDelaySlot ) begin
							epc_o <= current_inst_addr_i - 4 ;
							cause_o[31] <= 1'b1;
						end else begin
					  	epc_o <= current_inst_addr_i;
					  	cause_o[31] <= 1'b0;
						end
					end
					status_o[1] <= 1'b1;
					cause_o[6:2] <= 5'b01100;					
				end				
				32'h0000000e:   begin
					status_o[1] <= 1'b0;
				end
				default:				begin
				end
			endcase			
			
		end    //if
	end      //always
			
	always @ (*) begin
		if(rst == `Ref_RstEnable) begin
			data_o <= `Ref_ZeroWord;
		end else begin
				case (raddr_i) 
					`Ref_CP0_REG_COUNT:		begin
						data_o <= count_o ;
					end
					`Ref_CP0_REG_COMPARE:	begin
						data_o <= compare_o ;
					end
					`Ref_CP0_REG_STATUS:	begin
						data_o <= status_o ;
					end
					`Ref_CP0_REG_CAUSE:	begin
						data_o <= cause_o ;
					end
					`Ref_CP0_REG_EPC:	begin
						data_o <= epc_o ;
					end
					`Ref_CP0_REG_PrId:	begin
						data_o <= prid_o ;
					end
					`Ref_CP0_REG_CONFIG:	begin
						data_o <= config_o ;
					end	
					default: 	begin
					end			
				endcase  //case addr_i			
		end    //if
	end      //always

endmodule