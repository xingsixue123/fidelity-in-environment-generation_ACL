module RefModule(input clk, input rst, input data, output logic flag);
reg [2:0] st;reg accept_;always @(posedge clk or negedge rst) if(!rst) begin st<=0;accept_<=0;flag<=0;end else begin flag<=accept_;accept_<=0;case(st) 0:st<=data?1:0;1:st<=data?1:2;2:st<=data?3:0;3:begin if(data) begin accept_<=1;st<=1;end else st<=2;end default:st<=0;endcase end
endmodule
