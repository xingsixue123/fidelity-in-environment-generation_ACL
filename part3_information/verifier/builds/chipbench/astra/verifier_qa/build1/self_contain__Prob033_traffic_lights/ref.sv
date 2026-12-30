// Reference behavior derived from prompt.txt and the owner clarifications.
module RefModule(
    input wire clk,
    input wire rst_n,
    input wire pass_request,
    output logic [7:0] clock,
    output logic red,
    output logic yellow,
    output logic green);
// Predict the upcoming light at count 3, then pass it through two registers.
integer state, enable_state, light_state;
always @(posedge clk or negedge rst_n)
 if(!rst_n) begin state<=0; enable_state<=0; light_state<=0; clock<=10; red<=0; yellow<=0; green<=0; end
 else begin
   if(state==0) state<=1;
   else if(clock==3) state<=state==3 ? 1:state+1;
   enable_state<=state; light_state<=enable_state;
   red<=enable_state==1; green<=enable_state==2; yellow<=enable_state==3;
   if(enable_state!=light_state)
     case(enable_state) 1:clock<=10; 2:clock<=60; 3:clock<=5; endcase
   else if(green && pass_request && clock>10) clock<=10;
   else clock<=clock-1'b1;
 end
endmodule
