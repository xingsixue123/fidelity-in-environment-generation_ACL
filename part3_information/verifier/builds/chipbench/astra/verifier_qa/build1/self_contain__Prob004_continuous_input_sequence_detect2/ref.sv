// Reference behavior derived from prompt.txt and the owner clarifications.
module RefModule(
    input wire clk,
    input wire rst_n,
    input wire data,
    input wire data_valid,
    output logic match);
integer state;
assign match=rst_n && state==4;
always @(posedge clk or negedge rst_n)
 if(!rst_n) state<=0;
 else if(state==4) state<=(data_valid && !data) ? 1 : 0;
 else if(data_valid) case(state)
   0: state<=data ? 0:1;
   1: state<=data ? 2:1;
   2: state<=data ? 3:1;
   3: state<=data ? 0:4;
 endcase
endmodule
