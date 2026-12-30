module RefModule (input wire clk, input wire rst_n, input wire data, output logic match, output logic not_match);
integer phase; logic good; always @(posedge clk or negedge rst_n) if(!rst_n) begin phase<=0; good<=1; match<=0; not_match<=0; end else begin match<=0; not_match<=0; if(phase==5) begin match<=good && (data==0); not_match<=!(good && (data==0)); phase<=0; good<=1; end else begin good<=good && (data == ((phase==1 || phase==2 || phase==3)?1'b1:1'b0)); phase<=phase+1; end end
endmodule
