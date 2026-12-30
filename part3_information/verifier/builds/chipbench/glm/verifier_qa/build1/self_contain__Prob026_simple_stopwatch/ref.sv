module RefModule(input clk,input rst_n,output logic [5:0] second,output logic [5:0] minute);
  always @(posedge clk or negedge rst_n) begin
    if(!rst_n) begin second<=0;minute<=0; end
    else if(minute==6'd60 && second==6'd1) begin end
    else if(second==6'd60) begin second<=6'd1; if(minute!=6'd60) minute<=minute+6'd1; end
    else second<=second+6'd1;
  end
endmodule
