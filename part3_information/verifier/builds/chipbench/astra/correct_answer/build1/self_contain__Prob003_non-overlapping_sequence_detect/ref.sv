// Behavioral oracle. Interpretation choices are recorded in DECISIONS.md.
module RefModule(
    input clk,
    input rst_n,
    input data,
    output reg match,
    output reg not_match
);
reg [5:0] history;integer count;always @(posedge clk or negedge rst_n)
 if(!rst_n)begin history<=0;count<=0;match<=0;not_match<=0;end else begin
 history<={history[4:0],data};match<=0;not_match<=0;
 if(count==5)begin count<=0;match<=({history[4:0],data}==6'b011100);not_match<=({history[4:0],data}!=6'b011100);end else count<=count+1;end
endmodule
