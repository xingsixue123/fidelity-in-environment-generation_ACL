module RefModule(input A,input B,input Ci,output logic D,output logic Co);
  wire y0n,y1n,y2n,y3n,y4n,y5n,y6n,y7n;
  Ref_decoder_38 u_decoder(.E(1'b1),.A0(Ci),.A1(B),.A2(A),.Y0n(y0n),.Y1n(y1n),.Y2n(y2n),.Y3n(y3n),.Y4n(y4n),.Y5n(y5n),.Y6n(y6n),.Y7n(y7n));
  assign D=~(y1n & y2n & y4n & y7n);
  assign Co=~(y1n & y2n & y3n & y7n);
endmodule

module Ref_decoder_38(input E,input A0,input A1,input A2,output logic Y0n,output logic Y1n,output logic Y2n,output logic Y3n,output logic Y4n,output logic Y5n,output logic Y6n,output logic Y7n);
  always @(*) begin
    {Y7n,Y6n,Y5n,Y4n,Y3n,Y2n,Y1n,Y0n}=8'hff;
    if(E) case({A2,A1,A0})
      3'd0: Y0n=0; 3'd1: Y1n=0; 3'd2: Y2n=0; 3'd3: Y3n=0;
      3'd4: Y4n=0; 3'd5: Y5n=0; 3'd6: Y6n=0; default: Y7n=0;
    endcase
  end
endmodule
