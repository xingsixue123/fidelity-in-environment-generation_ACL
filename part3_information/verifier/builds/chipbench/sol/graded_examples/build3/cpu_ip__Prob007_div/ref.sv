`define Ref_RstEnable 1'b1
`define Ref_DivFree 2'b00
`define Ref_DivByZero 2'b01
`define Ref_DivOn 2'b10
`define Ref_DivEnd 2'b11
`define Ref_DivResultReady 1'b1
`define Ref_DivResultNotReady 1'b0
`define Ref_DivStart 1'b1
`define Ref_DivStop 1'b0
`define Ref_ZeroWord 32'h00000000
module RefModule(

	input	wire										clk,
	input wire										rst,
	
	input wire                    signed_div_i,
	input wire[31:0]              opdata1_i,
	input wire[31:0]		   				opdata2_i,
	input wire                    start_i,
	input wire                    annul_i,
	
	output reg[63:0]             result_o,
	output reg			             ready_o
);

	wire[32:0] div_temp;
	reg[5:0] cnt;
	reg[64:0] dividend;
	reg[1:0] state;
	reg[31:0] divisor;	 
	reg[31:0] temp_op1;
	reg[31:0] temp_op2;
	
	assign div_temp = {1'b0,dividend[63:32]} - {1'b0,divisor};

	always @ (posedge clk) begin
		if (rst == `Ref_RstEnable) begin
			state <= `Ref_DivFree;
			ready_o <= `Ref_DivResultNotReady;
			result_o <= {`Ref_ZeroWord,`Ref_ZeroWord};
		end else begin
		  case (state)
		  	`Ref_DivFree:			begin               //DivFree state
		  		if(start_i == `Ref_DivStart && annul_i == 1'b0) begin
		  			if(opdata2_i == `Ref_ZeroWord) begin
		  				state <= `Ref_DivByZero;
		  			end else begin
		  				state <= `Ref_DivOn;
		  				cnt <= 6'b000000;
		  				if(signed_div_i == 1'b1 && opdata1_i[31] == 1'b1 ) begin
		  					temp_op1 = ~opdata1_i + 1;
		  				end else begin
		  					temp_op1 = opdata1_i;
		  				end
		  				if(signed_div_i == 1'b1 && opdata2_i[31] == 1'b1 ) begin
		  					temp_op2 = ~opdata2_i + 1;
		  				end else begin
		  					temp_op2 = opdata2_i;
		  				end
		  				dividend <= {`Ref_ZeroWord,`Ref_ZeroWord};
              dividend[32:1] <= temp_op1;
              divisor <= temp_op2;
             end
          end else begin
						ready_o <= `Ref_DivResultNotReady;
						result_o <= {`Ref_ZeroWord,`Ref_ZeroWord};
				  end          	
		  	end
		  	`Ref_DivByZero:		begin               //DivByZero state
         	dividend <= {`Ref_ZeroWord,`Ref_ZeroWord};
          state <= `Ref_DivEnd;		 		
		  	end
		  	`Ref_DivOn:				begin               //DivOn state
		  		if(annul_i == 1'b0) begin
		  			if(cnt != 6'b100000) begin
               if(div_temp[32] == 1'b1) begin
                  dividend <= {dividend[63:0] , 1'b0};
               end else begin
                  dividend <= {div_temp[31:0] , dividend[31:0] , 1'b1};
               end
               cnt <= cnt + 1;
             end else begin
               if((signed_div_i == 1'b1) && ((opdata1_i[31] ^ opdata2_i[31]) == 1'b1)) begin
                  dividend[31:0] <= (~dividend[31:0] + 1);
               end
               if((signed_div_i == 1'b1) && ((opdata1_i[31] ^ dividend[64]) == 1'b1)) begin              
                  dividend[64:33] <= (~dividend[64:33] + 1);
               end
               state <= `Ref_DivEnd;
               cnt <= 6'b000000;            	
             end
		  		end else begin
		  			state <= `Ref_DivFree;
		  		end	
		  	end
		  	`Ref_DivEnd:			begin               //DivEnd state
        	result_o <= {dividend[64:33], dividend[31:0]};  
          ready_o <= `Ref_DivResultReady;
          if(start_i == `Ref_DivStop) begin
          	state <= `Ref_DivFree;
						ready_o <= `Ref_DivResultNotReady;
						result_o <= {`Ref_ZeroWord,`Ref_ZeroWord};       	
          end		  	
		  	end
		  endcase
		end
	end

endmodule