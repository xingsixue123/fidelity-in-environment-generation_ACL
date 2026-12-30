// Reference behavior derived from prompt.txt and the owner clarifications.
module RefModule(
    input wire clk,
    input wire rst_n,
    input wire data,
    output logic match,
    output logic not_match);
reg [4:0] history;
integer count;
always @(posedge clk or negedge rst_n)
 if(!rst_n) begin count<=0; history<=0; match<=0; not_match<=0; end
 else begin
   history<={history[3:0],data}; match<=0; not_match<=0;
   if(count==5) begin
     count<=0; match<=({history,data}==6'b011100); not_match<=({history,data}!=6'b011100);
   end else count<=count+1;
 end
endmodule
